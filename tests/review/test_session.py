"""Tests for invoiceai/review/session.py, with scripted answers. No API calls, no keyboard.

Each test makes a real review queue: the pipeline runs with fake readers and the
real JsonFileWriter into a temporary folder, then the review session works on it.
"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from fakes import FakeReader, ReaderError, atlas_reply, fake_load, found

from invoiceai.adapters.json_writer import JsonFileWriter
from invoiceai.core.checks import CHECKS
from invoiceai.models import Confidence, Invoice, State, Status
from invoiceai.pipeline import Pipeline
from invoiceai.review.session import ReviewSession

ALL_CHECKS = [check() for check in CHECKS.values()]
NAME = "inv.pdf.json"


def queue(tmp_path: Path, first, second) -> None:
    """Run one invoice through the pipeline so it lands in tmp_path/needs_review/."""
    pipeline = Pipeline(
        reader=FakeReader("model-a", first),
        checker=FakeReader("model-b", second),
        checks=ALL_CHECKS,
        writer=JsonFileWriter(tmp_path),
        load=fake_load,
    )
    result, _ = pipeline.run(Path("inv.pdf"))
    assert result.status is Status.NEEDS_REVIEW


def review(tmp_path: Path, answers: list[str]) -> list[str]:
    """Run a session with scripted answers; return everything it printed."""
    replies = iter(answers)
    printed: list[str] = []
    ReviewSession(tmp_path, ALL_CHECKS, ask=lambda prompt: next(replies), say=printed.append).run()
    assert next(replies, None) is None, "not every scripted answer was used"
    return printed


def approved(tmp_path: Path) -> Invoice:
    assert not (tmp_path / "needs_review" / NAME).exists()
    return Invoice.model_validate_json((tmp_path / "approved" / NAME).read_text())


def corrections(tmp_path: Path) -> list[dict]:
    return [json.loads(line) for line in (tmp_path / "corrections.jsonl").read_text().splitlines()]


def test_take_the_first_reading(tmp_path):
    queue(tmp_path, atlas_reply(), atlas_reply(invoice_number=found("AOS-77190")))

    printed = review(tmp_path, ["1"])

    result = approved(tmp_path)
    assert result.status is Status.APPROVED and result.reviewed is True
    assert result.invoice_number.value == "AOS-77109"
    assert result.invoice_number.confidence is Confidence.HIGH
    assert [issue.field for issue in result.issues] == ["invoice_number"]  # kept as a record
    assert "  [2] model-b: AOS-77190" in printed


def test_take_the_second_reading(tmp_path):
    queue(tmp_path, atlas_reply(), atlas_reply(invoice_number=found("AOS-77190")))

    review(tmp_path, ["2"])

    assert approved(tmp_path).invoice_number.raw == "AOS-77190"


def test_correction_is_recorded(tmp_path):
    queue(tmp_path, atlas_reply(), atlas_reply(invoice_number=found("AOS-77190")))

    review(tmp_path, ["2"])

    (line,) = corrections(tmp_path)
    assert line["file"] == "inv.pdf"
    assert line["field"] == "invoice_number"
    assert line["readings"] == {"model-a": "AOS-77109", "model-b": "AOS-77190"}
    assert line["chosen"] == "model-b"
    assert line["result"] == "AOS-77190"


def test_typed_value_is_converted_and_retried_until_certain(tmp_path):
    queue(tmp_path, atlas_reply(), atlas_reply(invoice_date=found("2026-07-21")))

    printed = review(tmp_path, ["t", "03/04/2026", "22.07.2026"])

    result = approved(tmp_path)
    assert result.invoice_date.raw == "22.07.2026"
    assert result.invoice_date.value == date(2026, 7, 22)
    assert "  '03/04/2026' is unclear: it could be day/month or month/day. Check the date on the invoice and type it. Try again." in printed
    assert corrections(tmp_path)[0]["chosen"] == "typed"


def test_unknown_answer_asks_again(tmp_path):
    queue(tmp_path, atlas_reply(), atlas_reply(invoice_number=found("AOS-77190")))

    printed = review(tmp_path, ["x", "3", "1"])

    assert printed.count("  Please choose one of the options.") == 2
    assert approved(tmp_path).invoice_number.value == "AOS-77109"


def test_skip_leaves_the_invoice_in_the_queue(tmp_path):
    queue(tmp_path, atlas_reply(), atlas_reply(invoice_number=found("AOS-77190")))

    review(tmp_path, ["s"])

    assert (tmp_path / "needs_review" / NAME).exists()
    assert not (tmp_path / "approved" / NAME).exists()
    assert not (tmp_path / "corrections.jsonl").exists()


def short_list_reply() -> dict:
    reply = atlas_reply()
    reply["line_items"]["items"].pop()  # model-b misses the last row
    return reply


def test_whole_list_choice(tmp_path):
    queue(tmp_path, atlas_reply(), short_list_reply())

    printed = review(tmp_path, ["1"])

    assert "  [2] model-b: 2 rows" in printed
    result = approved(tmp_path)
    assert len(result.line_items.items) == 3
    assert result.line_items.items[2].amount.value == Decimal("130.00")
    assert corrections(tmp_path)[0]["readings"] == {"model-a": "3 rows", "model-b": "2 rows"}


def test_failed_check_needs_an_explicit_yes(tmp_path):
    queue(tmp_path, atlas_reply(), short_list_reply())

    printed = review(tmp_path, ["2", "y"])  # 2 rows: 900 + 420 is not the subtotal 1,450

    assert "\nThe checks still find problems:" in printed
    assert len(approved(tmp_path).line_items.items) == 2


def test_failed_check_answered_no_stays_in_the_queue(tmp_path):
    queue(tmp_path, atlas_reply(), short_list_reply())

    review(tmp_path, ["2", "n"])

    assert (tmp_path / "needs_review" / NAME).exists()
    assert not (tmp_path / "corrections.jsonl").exists()


def test_one_model_failed_every_field_needs_a_decision(tmp_path):
    queue(tmp_path, atlas_reply(), ReaderError("timeout"))
    field_count = 7 + 3 + 3 * 5  # header fields, one tax row, three line-item rows

    review(tmp_path, ["1"] * field_count)

    result = approved(tmp_path)
    assert {field.confidence for _, field in result.fields()} == {Confidence.HIGH}
    assert result.due_date.state is State.MISSING


def test_no_readings_is_skipped(tmp_path):
    queue(tmp_path, ReaderError("down"), ReaderError("down"))

    printed = review(tmp_path, [])

    assert "No readings to review: fix the file and run it again. Skipped." in printed
    assert (tmp_path / "needs_review" / NAME).exists()


def test_uses_the_latest_run(tmp_path):
    queue(tmp_path, atlas_reply(), atlas_reply(invoice_number=found("OLD-1")))
    queue(tmp_path, atlas_reply(), atlas_reply(invoice_number=found("NEW-2")))

    printed = review(tmp_path, ["2"])

    assert "  [2] model-b: NEW-2" in printed
    assert approved(tmp_path).invoice_number.raw == "NEW-2"


def test_empty_queue(tmp_path):
    assert review(tmp_path, []) == ["Nothing to review."]
