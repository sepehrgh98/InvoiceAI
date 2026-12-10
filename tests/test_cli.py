"""Tests for invoiceai/cli.py, with a fake pipeline. No API calls."""

from pathlib import Path

from fakes import FakeReader, ReaderError, atlas_reply, fake_load

from invoiceai import cli
from invoiceai.adapters.json_writer import JsonFileWriter
from invoiceai.core.checks import CHECKS
from invoiceai.pipeline import Pipeline


def test_collect_files_from_a_folder(tmp_path):
    for name in ("b.png", "a.pdf", ".gitkeep", ".DS_Store", "notes.txt"):
        (tmp_path / name).write_bytes(b"")

    files = cli.collect_files([tmp_path])

    assert [f.name for f in files] == ["a.pdf", "b.png"]


def test_collect_files_keeps_files_given_by_name(tmp_path):
    # Named files are kept even with an unknown type: the pipeline sends them to review.
    assert cli.collect_files([tmp_path / "x.docx"]) == [tmp_path / "x.docx"]


def test_run_prints_one_line_per_file_and_a_summary(tmp_path, capsys):
    pipeline = Pipeline(
        reader=FakeReader("model-a", atlas_reply()),
        checker=FakeReader("model-b", atlas_reply()),
        checks=[check() for check in CHECKS.values()],
        writer=JsonFileWriter(tmp_path),
        load=fake_load,
    )
    bad = Pipeline(
        reader=FakeReader("model-a", atlas_reply()),
        checker=FakeReader("model-b", ReaderError("timeout")),
        checks=[],
        writer=JsonFileWriter(tmp_path),
        load=fake_load,
    )

    assert cli.run_files(pipeline, [Path("good.pdf")]) == 0
    assert cli.run_files(bad, [Path("bad.pdf")]) == 0

    out = capsys.readouterr().out
    assert "good.pdf" in out and "approved" in out
    assert "bad.pdf" in out and "needs_review" in out
    assert "1 files: 1 approved, 0 need review" in out
    assert "1 files: 0 approved, 1 need review" in out


def test_main_reads_config_and_runs(tmp_path, monkeypatch, capsys):
    config = tmp_path / "config.yaml"
    config.write_text("reader: {type: claude, model: x}\n")
    seen = {}

    def fake_build(settings):
        seen["config"] = settings
        return Pipeline(
            reader=FakeReader("model-a", atlas_reply()),
            checker=FakeReader("model-b", atlas_reply()),
            checks=[],
            writer=JsonFileWriter(tmp_path / "out"),
            load=fake_load,
        )

    monkeypatch.setattr(cli, "build_pipeline", fake_build)
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "a.pdf").write_bytes(b"")

    code = cli.main(["run", str(tmp_path / "in"), "--config", str(config)])

    assert code == 0
    assert seen["config"] == {"reader": {"type": "claude", "model": "x"}}
    assert (tmp_path / "out" / "approved" / "a.pdf.json").exists()
