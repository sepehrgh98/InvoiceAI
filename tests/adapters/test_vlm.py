"""Tests for invoiceai/adapters/vlm.py. No API calls."""

import json
from decimal import Decimal

import pytest
from replies import atlas_json, atlas_reply

from invoiceai.adapters.vlm import build_prompt, cost, invoice_schema, parse_reply
from invoiceai.ports import ReaderError


def test_prompt_has_instructions_and_schema():
    prompt = build_prompt()

    assert "exactly as printed" in prompt
    assert json.dumps(invoice_schema(), indent=2, ensure_ascii=False) in prompt


def test_schema_has_no_code_only_keys():
    text = json.dumps(invoice_schema())

    for key in ('"value"', '"confidence"', '"status"', '"issues"', '"meta"', '"reviewed"'):
        assert key not in text


def test_parse_reply():
    invoice = parse_reply(atlas_json())

    assert invoice.invoice_number.raw == "AOS-77109"
    assert invoice.total.value is None  # values are filled later by normalize


def test_parse_reply_not_json():
    with pytest.raises(ReaderError) as caught:
        parse_reply("Sorry, I cannot read this.")

    assert caught.value.raw_reply == "Sorry, I cannot read this."


def test_parse_reply_wrong_shape():
    with pytest.raises(ReaderError, match="does not match the schema"):
        parse_reply(json.dumps({"total": "5"}))


def test_parse_reply_rejects_value_filled_by_the_model():
    reply = atlas_reply(total={"raw": "$1,569.63", "state": "found", "value": "1569.63"})

    with pytest.raises(ReaderError, match="only code may fill"):
        parse_reply(json.dumps(reply))


def test_parse_reply_rejects_status_filled_by_the_model():
    reply = atlas_reply(status="approved")

    with pytest.raises(ReaderError, match="only code may fill"):
        parse_reply(json.dumps(reply))


def test_cost():
    # Sonnet 5.5: 5,000 input tokens at $2/M + 1,000 output tokens at $10/M = $0.01 + $0.01
    assert cost(5000, 1000, Decimal("2.00"), Decimal("10.00")) == Decimal("0.02")
