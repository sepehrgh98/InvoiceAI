"""Tests for evaluation/run.py and the `invoiceai-eval run` command, with fake readers. No API calls."""

import json
from pathlib import Path

import pytest
import yaml
from fakes import FakeReader, atlas_reply, fake_load

from evaluation.cli import main
from evaluation.run import GOLDEN_RUNS, SetupError, jobs_for, load_setup, preflight, run_setup, setup_names
from invoiceai.adapters.json_writer import JsonFileWriter
from invoiceai.core.checks import CHECKS
from invoiceai.pipeline import Pipeline, build_pipeline


@pytest.fixture
def datasets(tmp_path):
    """A tiny golden set (2 files) and silver set (3 files: 1 dev, 2 test)."""
    golden, silver = tmp_path / "golden", tmp_path / "silver"
    for folder, names in ((golden / "files", ["g1.png", "g2.pdf"]), (silver / "files", ["A01.pdf", "A02.png", "B01.pdf"])):
        folder.mkdir(parents=True)
        for name in names:
            (folder / name).write_bytes(b"x")
    (golden / "files" / ".DS_Store").write_bytes(b"x")
    (silver / "split.json").write_text(json.dumps({"dev": ["A02.png"], "test": ["A01.pdf", "B01.pdf"]}))
    return golden, silver


def fake_build(config: dict) -> Pipeline:
    """Like build_pipeline, but the readers are fakes that always read Atlas."""
    checker = FakeReader("fake-haiku", atlas_reply()) if "checker" in config else None
    return Pipeline(
        reader=FakeReader("fake-sonnet", atlas_reply()),
        checker=checker,
        checks=[CHECKS[name]() for name in config["checks"]],
        writer=JsonFileWriter(Path(config["output_dir"])),
        load=fake_load,
    )


# --- jobs ---------------------------------------------------------------------------


def test_dev_split_is_silver_dev_once(datasets):
    golden, silver = datasets

    [job] = jobs_for("dev", golden, silver)

    assert (job.dataset, [f.name for f in job.files], job.runs) == ("silver-dev", ["A02.png"], 1)


def test_test_split_is_golden_three_times_then_silver_test(datasets):
    golden, silver = datasets

    first, second = jobs_for("test", golden, silver)

    assert (first.dataset, [f.name for f in first.files], first.runs) == ("golden", ["g1.png", "g2.pdf"], GOLDEN_RUNS)
    assert (second.dataset, [f.name for f in second.files], second.runs) == ("silver-test", ["A01.pdf", "B01.pdf"], 1)


# --- run_setup ------------------------------------------------------------------------


def test_run_writes_outputs_readings_and_manifest(datasets, tmp_path):
    golden, silver = datasets
    results = tmp_path / "results"

    processed = run_setup("reference", load_setup("reference"), jobs_for("test", golden, silver), results, fake_build, say=lambda line: None)

    assert processed == 2 * GOLDEN_RUNS + 2
    run3 = results / "reference" / "golden" / "run3"
    assert sorted(p.name for p in (run3 / "approved").glob("*.json")) == ["g1.png.json", "g2.pdf.json"]
    readings = (run3 / "readings.jsonl").read_text().splitlines()
    assert [json.loads(line)["model"] for line in readings] == ["fake-sonnet", "fake-haiku"] * 2
    manifest = json.loads((run3 / "manifest.json").read_text())
    assert (manifest["setup"], manifest["dataset"], manifest["run"]) == ("reference", "golden", 3)
    assert manifest["config"]["checker"]["model"] == "claude-haiku-5-5"
    assert "output_dir" not in manifest["config"]
    assert (results / "reference" / "silver-test" / "run1" / "approved" / "B01.pdf.json").is_file()


def test_second_run_skips_what_is_done(datasets, tmp_path):
    golden, silver = datasets
    jobs = jobs_for("dev", golden, silver)
    said = []

    run_setup("reference", load_setup("reference"), jobs, tmp_path, fake_build, say=lambda line: None)
    processed = run_setup("reference", load_setup("reference"), jobs, tmp_path, fake_build, say=said.append)

    assert processed == 0
    assert said == ["reference / silver-dev / run 1: 0 to run, 1 already done"]


def test_single_reader_setup_logs_one_reading(datasets, tmp_path):
    golden, silver = datasets

    one_model = {key: value for key, value in load_setup("reference").items() if key != "checker"}

    run_setup("one-model", one_model, jobs_for("dev", golden, silver), tmp_path, fake_build, say=lambda line: None)

    lines = (tmp_path / "one-model" / "silver-dev" / "run1" / "readings.jsonl").read_text().splitlines()
    assert len(lines) == 1


# --- setups and preflight ------------------------------------------------------------------


def test_the_reference_setup_is_the_main_config(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")  # the Claude client needs a key to be created; nothing is sent
    main_config = yaml.safe_load(Path("config.yaml").read_text())
    reference = load_setup("reference")

    assert setup_names() == ["local", "local-gemma", "local-qwen", "reference"]
    assert {key: reference[key] for key in ("reader", "checker", "checks")} == {key: main_config[key] for key in ("reader", "checker", "checks")}
    assert build_pipeline(reference).checker.model == "claude-haiku-5-5"


def test_local_setups_use_the_same_checks():
    reference = load_setup("reference")
    pair, qwen, gemma = load_setup("local"), load_setup("local-qwen"), load_setup("local-gemma")

    assert (pair["reader"]["model"], pair["checker"]["model"]) == ("qwen2.5vl:7b", "gemma3:12b")
    assert "checker" not in qwen and "checker" not in gemma
    assert pair["checks"] == qwen["checks"] == gemma["checks"] == reference["checks"]


def test_unknown_setup():
    with pytest.raises(SetupError, match="Unknown setup 'gpt'"):
        load_setup("gpt")


def test_preflight_needs_the_anthropic_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(SetupError, match="ANTHROPIC_API_KEY is not set"):
        preflight(load_setup("reference"))


def test_preflight_needs_a_local_model_pulled():
    local = {"reader": {"type": "ollama", "model": "qwen2.5vl:7b"}, "checks": []}

    with pytest.raises(SetupError, match="ollama pull qwen2.5vl:7b"):
        preflight(local, ollama_models=lambda: ["llama3:8b"])

    preflight(local, ollama_models=lambda: ["qwen2.5vl:7b"])  # no error


def test_run_command_stops_before_spending_if_a_setup_cannot_run(monkeypatch, capsys):
    monkeypatch.setattr("evaluation.cli.load_dotenv", lambda: None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    assert main(["run", "--split", "dev", "--setups", "reference"]) == 1
    assert "Not started: ANTHROPIC_API_KEY is not set" in capsys.readouterr().out
