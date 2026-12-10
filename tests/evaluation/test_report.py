"""Tests for evaluation/metrics.py, ablation.py and report.py. Fake readers only, no API calls."""

import json
from decimal import Decimal
from pathlib import Path

import pytest
from fakes import FakeReader, FakeWriter, atlas_reply, fake_load

from evaluation.ablation import load_readings, replay
from evaluation.answer_key import load_key, save_key
from evaluation.cli import report_command
from evaluation.metrics import Measured, f1, flag_metrics, line_metrics, ratio, summarize
from evaluation.report import build_report, evaluate_dataset, field_group, setups_in, show_runs
from evaluation.run import Job, jobs_for, load_setup, run_setup
from evaluation.score import DocumentScore, FieldScore, Outcome, score_reading
from invoiceai.adapters.json_writer import JsonFileWriter
from invoiceai.core.checks import CHECKS
from invoiceai.models import Invoice, Status
from invoiceai.pipeline import Pipeline
from invoiceai.ports import ReaderError

ATLAS_KEY = Path("datasets/golden/keys/02_atlas_office_invoice_sample.png.json")
CHECK_NAMES = load_setup("reference")["checks"]


def doc(expected: Status, status: Status | None, outcomes: list[Outcome] = (), rows: tuple[int, int, int] = (0, 0, 0)) -> DocumentScore:
    fields = [FieldScore(f"f{i}", outcome, None, None) for i, outcome in enumerate(outcomes)]
    return DocumentScore("x", fields, *rows, expected_status=expected, status=status)


OK, REVIEW = Status.APPROVED, Status.NEEDS_REVIEW
RIGHT, WRONG, HUMAN = Outcome.RIGHT, Outcome.WRONG, Outcome.SENT_TO_HUMAN


# --- metrics ---------------------------------------------------------------------------


def test_nothing_to_divide_by_is_none():
    assert ratio(0, 0) is None
    assert f1(None, 0.5) is None
    assert f1(0.0, 0.0) == 0.0
    assert f1(0.5, 1.0) == pytest.approx(2 / 3)


def test_flag_metrics():
    scores = [
        doc(OK, OK, [RIGHT]),  # true negative
        doc(OK, OK, [WRONG]),  # approved but wrong
        doc(REVIEW, REVIEW, [RIGHT]),  # caught
        doc(OK, REVIEW, [RIGHT]),  # false alarm
    ]

    metrics = flag_metrics(scores)

    assert metrics["approved_but_wrong"] == 0.5  # 1 of 2 approved
    assert metrics["recall"] == 0.5  # 1 of 2 positives flagged
    assert metrics["precision"] == 0.5  # 1 of 2 flagged
    assert metrics["false_alarm"] == 0.5  # 1 of 2 negatives flagged
    assert metrics["automation"] == 0.5


def test_no_positive_invoices_gives_no_recall():
    metrics = flag_metrics([doc(OK, OK, [RIGHT])])

    assert (metrics["recall"], metrics["precision"], metrics["f1"], metrics["approved_but_wrong"]) == (None, None, None, 0.0)


def test_field_and_line_metrics():
    scores = [doc(OK, OK, [RIGHT, RIGHT, WRONG, HUMAN], rows=(3, 2, 2))]

    values = summarize([Measured(scores[0], Decimal("0.02"), 3000)])

    assert values["field_accuracy"] == 0.5
    assert values["field_precision"] == pytest.approx(2 / 3)
    assert values["field_coverage"] == 0.75
    assert line_metrics(scores) == {"line_precision": 1.0, "line_recall": pytest.approx(2 / 3), "line_f1": pytest.approx(0.8)}
    assert (values["cost"], values["latency"]) == (pytest.approx(0.02), 3.0)


def test_summary_of_nothing():
    assert all(value is None for value in summarize([]).values())


# --- ablation --------------------------------------------------------------------------


def test_replay_gives_what_single_reader_mode_gives():
    checks = [CHECKS[name]() for name in CHECK_NAMES]
    reading = FakeReader("sonnet", atlas_reply()).read([])
    live = Pipeline(reader=FakeReader("sonnet", atlas_reply()), checker=None, checks=checks, writer=FakeWriter(), load=fake_load)
    expected, _ = live.run(Path("atlas.png"))

    replayed = replay("sonnet", reading, checks)

    assert replayed.status is Status.APPROVED
    assert replayed.model_dump(exclude={"meta"}) == expected.model_dump(exclude={"meta"})


def test_replay_of_a_broken_reading_flags_it():
    checks = [CHECKS[name]() for name in CHECK_NAMES]
    reading = FakeReader("sonnet", atlas_reply(total={"raw": "$1,600.00", "state": "found"})).read([])

    replayed = replay("sonnet", reading, checks)

    assert replayed.status is Status.NEEDS_REVIEW
    assert any(issue.field == "total" for issue in replayed.issues)


def test_a_failed_reading_sends_every_field_to_a_human():
    replayed = replay("sonnet", ReaderError("timed out"), [CHECKS[name]() for name in CHECK_NAMES])

    score = score_reading(replayed, load_key(ATLAS_KEY))

    assert replayed.status is Status.NEEDS_REVIEW
    assert {field.outcome for field in score.fields} == {HUMAN}


def test_load_readings(tmp_path):
    reading = FakeReader("sonnet", atlas_reply()).read([])
    path = tmp_path / "readings.jsonl"
    path.write_text(
        json.dumps({"file": "a.png", "model": "sonnet", "reading": reading.model_dump(mode="json")}) + "\n"
        + json.dumps({"file": "a.png", "model": "haiku", "error": "bad JSON", "raw_reply": "{"}) + "\n"
    )

    loaded = load_readings(path)

    assert isinstance(loaded["a.png"]["sonnet"], Invoice)
    assert isinstance(loaded["a.png"]["haiku"], ReaderError)


# --- report ----------------------------------------------------------------------------


@pytest.fixture
def run_folder(tmp_path):
    """A golden set of two Atlas copies, run once with fakes. g2's key has a different total, so it is approved but wrong."""
    golden, silver = tmp_path / "golden", tmp_path / "silver"
    (golden / "files").mkdir(parents=True)
    (golden / "keys").mkdir()
    (silver / "files").mkdir(parents=True)
    (silver / "keys").mkdir()
    (silver / "split.json").write_text(json.dumps({"dev": [], "test": [], "audit_round": 1}))
    for name in ("g1.png", "g2.png"):
        (golden / "files" / name).write_bytes(b"x")
        key = load_key(ATLAS_KEY).model_copy(update={"file": name})
        if name == "g2.png":
            key = key.model_copy(update={"total": Decimal("1600.00")})
        save_key(key, golden / "keys" / f"{name}.json")

    [golden_job, _] = jobs_for("test", golden, silver)
    jobs = [Job(golden_job.dataset, golden_job.files, runs=1)]
    results = tmp_path / "results"
    run_setup("reference", load_setup("reference"), jobs, results, fake_build, say=lambda line: None)
    return results, golden, silver


def fake_build(config: dict) -> Pipeline:
    """Fake readers named after the setup's own models, all reading Atlas."""
    checker = FakeReader(config["checker"]["model"], atlas_reply()) if "checker" in config else None
    return Pipeline(
        reader=FakeReader(config["reader"]["model"], atlas_reply()),
        checker=checker,
        checks=[CHECKS[name]() for name in config["checks"]],
        writer=JsonFileWriter(Path(config["output_dir"])),
        load=fake_load,
    )


def test_every_row_is_scored(run_folder):
    results, golden, silver = run_folder

    result = evaluate_dataset("golden", results, golden, silver)

    assert list(result.rows) == ["reference (both models)", "claude-sonnet-5-5 alone", "claude-haiku-5-5 alone"]
    assert [item.file for item in result.rows["reference (both models)"][0]] == ["g1.png", "g2.png"]
    assert sorted(result.readings) == ["claude-haiku-5-5", "claude-sonnet-5-5"]


def test_report_has_four_parts_and_the_error(run_folder):
    results, golden, silver = run_folder

    report = build_report("test", results, golden, silver)

    for part in ("## 1. Summary", "## 2. Per-field accuracy", "## 3. Error list", "## 4. Dataset notes"):
        assert part in report
    assert "| reference (both models) | 1 | g2.png | (invoice) | approved | approved | approved but needed a human |" in report
    assert "| reference (both models) | 1 | g2.png | total | 1600.00 | 1569.63 | no check flagged it |" in report
    assert "| reference (both models) | 50.0% |" in report  # 1 of 2 approved invoices was wrong


def test_report_without_runs(tmp_path):
    assert "No runs found." in build_report("dev", tmp_path, tmp_path, tmp_path)


def test_report_command_writes_the_file(run_folder, tmp_path, monkeypatch):
    results, golden, silver = run_folder
    monkeypatch.setattr("evaluation.cli.build_report", lambda split: build_report(split, results, golden, silver))

    assert report_command("test", tmp_path / "out" / "report.md") == 0
    assert "## 3. Error list" in (tmp_path / "out" / "report.md").read_text()


def test_formatting():
    assert field_group("line_items[2].amount") == "line_items.amount"
    assert show_runs("recall", [0.5]) == "50.0%"
    assert show_runs("recall", [0.5, 1.0, 1.0]) == "83.3% (50.0%–100.0%)"
    assert show_runs("recall", [None, None]) == "–"


def test_every_setup_gets_its_rows_reference_first(run_folder):
    results, golden, silver = run_folder
    [golden_job, _] = jobs_for("test", golden, silver)
    run_setup("local", load_setup("local"), [Job("golden", golden_job.files, runs=1)], results, fake_build, say=lambda line: None)

    result = evaluate_dataset("golden", results, golden, silver)

    assert setups_in(results) == ["reference", "local"]
    assert result.finals == ["reference (both models)", "local (both models)"]
    assert "qwen2.5vl:7b alone" in result.rows and "gemma3:12b alone" in result.rows


def test_a_solo_run_is_one_row_and_its_speed_is_reported(run_folder):
    results, golden, silver = run_folder
    (silver / "files" / "A01.png").write_bytes(b"x")
    save_key(load_key(ATLAS_KEY).model_copy(update={"file": "A01.png"}), silver / "keys" / "A01.png.json")
    dev = [Job("silver-dev", [silver / "files" / "A01.png"], runs=1)]
    run_setup("local-qwen", load_setup("local-qwen"), dev, results, fake_build, say=lambda line: None)

    assert list(evaluate_dataset("silver-dev", results, golden, silver).rows) == ["qwen2.5vl:7b solo run"]
    assert "| qwen2.5vl:7b solo run | 0.0 |" in build_report("test", results, golden, silver)  # fakes take 10 ms
