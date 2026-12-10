"""Tests for invoiceai/pipeline.py, with fake readers and writer. No API calls."""

import threading
from decimal import Decimal
from pathlib import Path

import pytest
from fakes import FakeReader, FakeWriter, ReaderError, atlas_reply, failing_load, fake_load, found

from invoiceai.adapters.claude_reader import ClaudeReader
from invoiceai.adapters.json_writer import JsonFileWriter
from invoiceai.adapters.ocr_reader import OcrReader
from invoiceai.adapters.ollama_reader import OllamaReader
from invoiceai.core.checks import CHECKS
from invoiceai.models import Confidence, Invoice, State, Status
from invoiceai.pipeline import Pipeline, build_pipeline

SONNET, HAIKU = "claude-sonnet-5-5", "claude-haiku-5-5"
SOURCE = Path("samples/02_atlas_office_invoice_sample.png")
ALL_CHECKS = [check() for check in CHECKS.values()]


def make_pipeline(reader_reply, checker_reply, load=fake_load, **reader_options):
    writer = FakeWriter()
    pipeline = Pipeline(
        reader=FakeReader(SONNET, reader_reply, cost="0.02", **reader_options),
        checker=FakeReader(HAIKU, checker_reply, cost="0.001", **reader_options),
        checks=ALL_CHECKS,
        writer=writer,
        load=load,
    )
    return pipeline, writer


def confidences(invoice: Invoice) -> set[Confidence]:
    return {field.confidence for _, field in invoice.fields()}


def test_both_agree_and_checks_pass_is_approved():
    pipeline, writer = make_pipeline(atlas_reply(), atlas_reply())

    result, saved = pipeline.run(SOURCE)

    assert result.status is Status.APPROVED
    assert result.issues == []
    assert confidences(result) == {Confidence.HIGH}
    assert result.total.value == Decimal("1569.63")
    assert saved == Path("memory/approved/02_atlas_office_invoice_sample.png.json")


def test_meta_combines_both_readings():
    pipeline, _ = make_pipeline(atlas_reply(), atlas_reply())

    result, _ = pipeline.run(SOURCE)

    assert result.meta.models == [SONNET, HAIKU]
    assert result.meta.cost_usd == Decimal("0.021")
    assert result.meta.latency_ms >= 0


def test_writer_gets_the_result_and_both_raw_readings():
    pipeline, writer = make_pipeline(atlas_reply(), atlas_reply())

    result, _ = pipeline.run(SOURCE)

    invoice, source, readings = writer.saved[0]
    assert invoice is result
    assert source == SOURCE
    assert [model for model, _ in readings] == [SONNET, HAIKU]
    assert readings[0][1].total.raw == "$1,569.63"
    assert readings[0][1].total.value is None  # logged as the model sent it, before normalize


def test_disagreement_goes_to_review():
    pipeline, _ = make_pipeline(atlas_reply(), atlas_reply(invoice_number=found("AOS-77190")))

    result, saved = pipeline.run(SOURCE)

    assert result.status is Status.NEEDS_REVIEW
    assert [issue.field for issue in result.issues] == ["invoice_number"]
    assert result.invoice_number.confidence is Confidence.LOW
    assert result.total.confidence is Confidence.HIGH
    assert saved.parent.name == "needs_review"


def test_failed_check_goes_to_review():
    wrong_total = atlas_reply(total=found("$1,579.63"))
    pipeline, _ = make_pipeline(wrong_total, wrong_total)

    result, _ = pipeline.run(SOURCE)

    assert result.status is Status.NEEDS_REVIEW
    assert [issue.field for issue in result.issues] == ["total"]


def test_one_model_failed_shows_the_other_reading_all_low():
    pipeline, writer = make_pipeline(atlas_reply(), ReaderError("timeout after 3 retries", raw_reply=None))

    result, _ = pipeline.run(SOURCE)

    assert result.status is Status.NEEDS_REVIEW
    assert result.issues[0].field == "reader"
    assert result.issues[0].reason == "claude-haiku-5-5 failed: timeout after 3 retries"
    assert result.total.value == Decimal("1569.63")  # the answer that came is kept for the reviewer
    assert confidences(result) == {Confidence.LOW}
    assert isinstance(writer.saved[0][2][1][1], ReaderError)


def test_both_models_failed():
    pipeline, _ = make_pipeline(ReaderError("Reply does not match the schema"), ReaderError("Ollama not running"))

    result, _ = pipeline.run(SOURCE)

    assert result.status is Status.NEEDS_REVIEW
    assert len(result.issues) == 2
    assert result.total.state is State.UNREADABLE
    assert result.line_items.state is State.UNREADABLE
    assert confidences(result) == {Confidence.LOW}
    assert result.meta.cost_usd == Decimal("0.00")


def test_unexpected_reader_crash_still_goes_to_review():
    pipeline, _ = make_pipeline(atlas_reply(), RuntimeError("bug"))

    result, _ = pipeline.run(SOURCE)

    assert result.status is Status.NEEDS_REVIEW
    assert result.issues[0].reason == "claude-haiku-5-5 failed: Unexpected error: RuntimeError('bug')"


def test_file_that_cannot_be_loaded_goes_to_review_without_calling_models():
    pipeline, writer = make_pipeline(atlas_reply(), atlas_reply(), load=failing_load)

    result, _ = pipeline.run(Path("invoice.docx"))

    assert result.status is Status.NEEDS_REVIEW
    assert result.issues[0].field == "file"
    assert result.issues[0].reason == "File could not be opened: Unsupported file type '.docx'"
    assert pipeline.reader.calls == 0
    assert writer.saved[0][2] == []


def test_readers_run_at_the_same_time():
    # Each reader waits until the other has started. Run one after the other, the wait times out.
    both_started = threading.Barrier(2, timeout=5)
    pipeline, _ = make_pipeline(atlas_reply(), atlas_reply(), before_read=both_started.wait)

    result, _ = pipeline.run(SOURCE)

    assert result.status is Status.APPROVED


# --- single-reader mode ------------------------------------------------------


def make_single_pipeline(reply, load=fake_load):
    writer = FakeWriter()
    pipeline = Pipeline(
        reader=FakeReader(HAIKU, reply, cost="0.001"),
        checker=None,
        checks=ALL_CHECKS,
        writer=writer,
        load=load,
    )
    return pipeline, writer


def test_single_reader_clean_invoice_is_approved():
    pipeline, writer = make_single_pipeline(atlas_reply())

    result, _ = pipeline.run(SOURCE)

    assert result.status is Status.APPROVED
    assert result.issues == []
    assert confidences(result) == {Confidence.HIGH}
    assert result.meta.models == [HAIKU]
    assert result.meta.cost_usd == Decimal("0.001")
    assert [model for model, _ in writer.saved[0][2]] == [HAIKU]


def test_single_reader_failed_check_marks_only_that_field_low():
    pipeline, _ = make_single_pipeline(atlas_reply(total=found("$1,579.63")))

    result, _ = pipeline.run(SOURCE)

    assert result.status is Status.NEEDS_REVIEW
    assert [issue.field for issue in result.issues] == ["total"]
    assert result.total.confidence is Confidence.LOW
    assert result.invoice_number.confidence is Confidence.HIGH  # not "all low" as when a model fails


def test_single_reader_failure_goes_to_review():
    pipeline, _ = make_single_pipeline(ReaderError("timeout after 3 retries"))

    result, _ = pipeline.run(SOURCE)

    assert result.status is Status.NEEDS_REVIEW
    assert result.issues[0].reason == "claude-haiku-5-5 failed: timeout after 3 retries"
    assert result.total.state is State.UNREADABLE
    assert confidences(result) == {Confidence.LOW}


# --- build_pipeline ----------------------------------------------------------


def config(**changes) -> dict:
    base = {
        "reader": {"type": "claude", "model": SONNET},
        "checker": {"type": "ollama", "model": "qwen2.5vl:7b"},
        "checks": ["total", "dates"],
        "output_dir": "outputs/",
    }
    base.update(changes)
    return base


def test_build_pipeline_from_config():
    pipeline = build_pipeline(config())

    assert isinstance(pipeline.reader, ClaudeReader) and pipeline.reader.model == SONNET
    assert isinstance(pipeline.checker, OllamaReader) and pipeline.checker.model == "qwen2.5vl:7b"
    assert [check.name for check in pipeline.checks] == ["total", "dates"]
    assert isinstance(pipeline.writer, JsonFileWriter)


def test_build_pipeline_without_checker_is_single_reader():
    settings = config()
    del settings["checker"]

    pipeline = build_pipeline(settings)

    assert pipeline.checker is None
    assert pipeline.readers == [pipeline.reader]


def test_build_pipeline_with_ocr_reader():
    pipeline = build_pipeline(config(reader={"type": "ocr", "model": SONNET}))

    assert isinstance(pipeline.reader, OcrReader) and pipeline.reader.model == SONNET


def test_build_pipeline_rejects_unknown_reader_type():
    with pytest.raises(ValueError, match="Unknown reader type 'gpt'"):
        build_pipeline(config(checker={"type": "gpt", "model": "x"}))


def test_build_pipeline_rejects_unknown_check():
    with pytest.raises(ValueError, match="Unknown check 'spelling'"):
        build_pipeline(config(checks=["total", "spelling"]))
