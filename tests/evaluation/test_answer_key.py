"""Tests for evaluation/answer_key.py. No API calls."""

import json
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from evaluation.answer_key import load_key
from invoiceai.models import Status

KEY = {
    "file": "02_atlas_office_invoice_sample.png",
    "expected_status": "approved",
    "vendor_name": "Atlas Office Supply Co.",
    "invoice_number": "AOS-77109",
    "invoice_date": "2026-07-22",
    "due_date": None,
    "currency": "USD",
    "subtotal": "1450.00",
    "taxes": [{"label": "Sales tax", "rate": "8.25", "amount": "119.63"}],
    "total": "1569.63",
    "line_items": [
        {"item_code": "ST-240", "description": "Ergonomic task chair", "quantity": "5", "unit_price": "180.00", "amount": "900.00"}
    ],
}


def write(tmp_path, data: dict):
    path = tmp_path / "key.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_load_key_gives_typed_values(tmp_path):
    key = load_key(write(tmp_path, KEY))

    assert key.expected_status is Status.APPROVED
    assert key.invoice_date == date(2026, 7, 22)
    assert key.due_date is None
    assert key.total == Decimal("1569.63")
    assert key.taxes[0].rate == Decimal("8.25")
    assert key.line_items[0].item_code == "ST-240"
    assert key.note == ""


def test_typo_in_a_key_name_is_an_error(tmp_path):
    data = dict(KEY, totl="1569.63")

    with pytest.raises(ValidationError):
        load_key(write(tmp_path, data))


def test_every_field_must_be_written_even_if_null(tmp_path):
    data = dict(KEY)
    del data["due_date"]

    with pytest.raises(ValidationError):
        load_key(write(tmp_path, data))


def test_amount_that_is_not_a_number_is_an_error(tmp_path):
    with pytest.raises(ValidationError):
        load_key(write(tmp_path, dict(KEY, total="abc")))
