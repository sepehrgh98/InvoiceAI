"""Tests for the schema in invoiceai/models.py. No API calls."""

import json
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from invoiceai.models import (
    Confidence,
    Field,
    Invoice,
    Issue,
    LineItem,
    LineItems,
    State,
    Status,
    Tax,
    Taxes,
)

CODE_ONLY_KEYS = {"value", "confidence", "status", "reviewed", "issues", "meta"}


def found(raw: str) -> dict:
    """A field as the model returns it: only raw and state."""
    return {"raw": raw, "state": "found"}


def model_reply() -> dict:
    """A complete reply as the model would send it."""
    return {
        "vendor_name": found("Atlas Office Supply"),
        "invoice_number": found("AOS-77109"),
        "invoice_date": found("Jul 22, 2026"),
        "due_date": {"raw": None, "state": "missing"},
        "currency": found("USD"),
        "subtotal": found("$1,450.00"),
        "taxes": {
            "state": "found",
            "items": [
                {"label": found("Sales tax"), "rate": found("8.25%"), "amount": found("$119.63")},
            ],
        },
        "total": found("$1,569.63"),
        "line_items": {
            "state": "found",
            "items": [
                {
                    "item_code": found("PPR-500"),
                    "description": found("Paper"),
                    "quantity": found("10"),
                    "unit_price": found("$145.00"),
                    "amount": found("$1,450.00"),
                },
            ],
        },
    }


def collect_keys(node) -> set[str]:
    """Every dictionary key anywhere inside a JSON schema."""
    if isinstance(node, dict):
        keys = set(node)
        for child in node.values():
            keys |= collect_keys(child)
        return keys
    if isinstance(node, list):
        return set().union(*(collect_keys(child) for child in node)) if node else set()
    return set()


def test_model_reply_parses_and_code_keys_start_empty():
    invoice = Invoice.model_validate(model_reply())

    assert invoice.invoice_number.raw == "AOS-77109"
    assert invoice.due_date.state is State.MISSING
    assert invoice.total.value is None
    assert invoice.total.confidence is None


def test_safe_defaults():
    invoice = Invoice.model_validate(model_reply())

    assert invoice.status is Status.NEEDS_REVIEW
    assert invoice.reviewed is False
    assert invoice.issues == []
    assert invoice.meta.models == []


def test_defaults_are_not_shared_between_invoices():
    first = Invoice.model_validate(model_reply())
    second = Invoice.model_validate(model_reply())

    first.issues.append(Issue(field="total", reason="test"))
    first.meta.models.append("x")

    assert second.issues == []
    assert second.meta.models == []


def test_round_trip_keeps_decimals_exact_and_writes_them_as_strings():
    invoice = Invoice.model_validate(model_reply())
    invoice.total.value = Decimal("1569.63")
    invoice.invoice_date.value = date(2026, 7, 22)
    invoice.taxes.items[0].amount.value = Decimal("119.63")

    text = invoice.model_dump_json()
    data = json.loads(text)
    assert data["total"]["value"] == "1569.63"
    assert data["invoice_date"]["value"] == "2026-07-22"
    assert data["meta"]["cost_usd"] == "0.00"

    again = Invoice.model_validate_json(text)
    assert again == invoice
    assert again.total.value == Decimal("1569.63")


def test_schema_for_the_model_hides_code_only_keys():
    keys = collect_keys(Invoice.model_json_schema())

    assert keys.isdisjoint(CODE_ONLY_KEYS)
    assert {"raw", "state", "taxes", "line_items"} <= keys


def test_schema_for_the_model_requires_every_key():
    schema = Invoice.model_json_schema()
    field_schema = next(d for name, d in schema["$defs"].items() if name.startswith("Field"))

    assert set(schema["required"]) == set(schema["properties"])
    assert set(field_schema["required"]) == {"raw", "state"}


def test_schema_for_the_model_carries_descriptions():
    schema = Invoice.model_json_schema()

    for name, prop in schema["properties"].items():
        assert prop.get("description"), f"{name} has no description"


def test_unknown_key_is_rejected():
    reply = model_reply()
    reply["vendor_address"] = found("1 Main St")

    with pytest.raises(ValidationError):
        Invoice.model_validate(reply)


def test_missing_key_is_rejected():
    reply = model_reply()
    del reply["total"]

    with pytest.raises(ValidationError):
        Invoice.model_validate(reply)


def test_bad_state_is_rejected():
    reply = model_reply()
    reply["total"]["state"] = "maybe"

    with pytest.raises(ValidationError):
        Invoice.model_validate(reply)


def test_enums_are_written_as_plain_strings():
    field = Field[Decimal](raw="1.00", state=State.FOUND, value=Decimal("1.00"), confidence=Confidence.LOW)

    assert json.loads(field.model_dump_json()) == {
        "raw": "1.00",
        "state": "found",
        "value": "1.00",
        "confidence": "low",
    }


def test_rows_build_from_python():
    tax = Tax(
        label=Field[str](raw="VAT", state=State.FOUND),
        rate=Field[Decimal](raw="19%", state=State.FOUND, value=Decimal("19")),
        amount=Field[Decimal](raw="19,00 €", state=State.FOUND),
    )
    taxes = Taxes(state=State.FOUND, items=[tax])
    empty = LineItems(state=State.MISSING, items=[])

    assert taxes.items[0].rate.value == Decimal("19")
    assert empty.items == []
    assert LineItem.model_fields.keys() == {"item_code", "description", "quantity", "unit_price", "amount"}


def test_fields_lists_every_field_with_its_path():
    invoice = Invoice.model_validate(model_reply())

    paths = [path for path, _ in invoice.fields()]

    assert paths == [
        "vendor_name", "invoice_number", "invoice_date", "due_date", "currency", "subtotal", "total",
        "taxes[0].label", "taxes[0].rate", "taxes[0].amount",
        "line_items[0].item_code", "line_items[0].description", "line_items[0].quantity", "line_items[0].unit_price", "line_items[0].amount",
    ]
    assert dict(invoice.fields())["taxes[0].rate"].raw == "8.25%"
