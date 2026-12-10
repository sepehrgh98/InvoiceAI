"""Tests for invoiceai/adapters/json_writer.py, in a temporary folder. No API calls."""

import json
from pathlib import Path

from invoiceai.adapters.json_writer import JsonFileWriter
from invoiceai.models import Invoice, Status
from invoiceai.ports import ReaderError

SOURCE = Path("samples/a.pdf")
UNREADABLE = {"raw": None, "state": "unreadable"}


def invoice(status: Status) -> Invoice:
    data = {name: UNREADABLE for name in
            ("vendor_name", "invoice_number", "invoice_date", "due_date", "currency", "subtotal", "total")}
    data["taxes"] = {"state": "missing", "items": []}
    data["line_items"] = {"state": "missing", "items": []}
    result = Invoice.model_validate(data)
    result.status = status
    return result


def test_approved_goes_to_approved_folder(tmp_path):
    saved = JsonFileWriter(tmp_path).write(invoice(Status.APPROVED), SOURCE, [])

    assert saved == tmp_path / "approved" / "a.pdf.json"
    assert Invoice.model_validate_json(saved.read_text()).status is Status.APPROVED


def test_needs_review_goes_to_review_folder(tmp_path):
    saved = JsonFileWriter(tmp_path).write(invoice(Status.NEEDS_REVIEW), SOURCE, [])

    assert saved == tmp_path / "needs_review" / "a.pdf.json"


def test_same_name_different_type_does_not_overwrite(tmp_path):
    writer = JsonFileWriter(tmp_path)

    writer.write(invoice(Status.APPROVED), Path("a.pdf"), [])
    writer.write(invoice(Status.APPROVED), Path("a.png"), [])

    assert sorted(p.name for p in (tmp_path / "approved").iterdir()) == ["a.pdf.json", "a.png.json"]


def test_rerun_moves_the_result_and_removes_the_old_copy(tmp_path):
    writer = JsonFileWriter(tmp_path)
    writer.write(invoice(Status.NEEDS_REVIEW), SOURCE, [])

    writer.write(invoice(Status.APPROVED), SOURCE, [])

    assert (tmp_path / "approved" / "a.pdf.json").exists()
    assert not (tmp_path / "needs_review" / "a.pdf.json").exists()


def test_readings_are_appended_to_the_log(tmp_path):
    writer = JsonFileWriter(tmp_path)
    reading = invoice(Status.NEEDS_REVIEW)
    error = ReaderError("Reply does not match the schema (3 errors).", raw_reply='{"total": 5}')

    writer.write(invoice(Status.NEEDS_REVIEW), SOURCE, [("model-a", reading), ("model-b", error)])
    writer.write(invoice(Status.NEEDS_REVIEW), SOURCE, [("model-a", reading)])

    lines = [json.loads(line) for line in (tmp_path / "readings.jsonl").read_text().splitlines()]
    assert len(lines) == 3
    assert lines[0]["file"] == "a.pdf" and lines[0]["model"] == "model-a"
    assert lines[0]["reading"]["total"]["state"] == "unreadable"
    assert lines[1]["error"] == "Reply does not match the schema (3 errors)."
    assert lines[1]["raw_reply"] == '{"total": 5}'
    assert "time" in lines[2]
