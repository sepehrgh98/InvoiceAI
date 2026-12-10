"""Tests for invoiceai/core/decide.py. No API calls."""

from invoiceai.core.decide import decide
from invoiceai.core.normalize import normalize_invoice
from invoiceai.models import Confidence, Invoice, Issue, Status


def found(raw: str) -> dict:
    return {"raw": raw, "state": "found"}


def line(description: str, quantity: str, unit_price: str, amount: str, item_code: str | None = None) -> dict:
    return {
        "item_code": found(item_code) if item_code else {"raw": None, "state": "missing"},
        "description": found(description),
        "quantity": found(quantity),
        "unit_price": found(unit_price),
        "amount": found(amount),
    }


def atlas() -> Invoice:
    """Atlas Office, merged and normalized."""
    return normalize_invoice(
        Invoice.model_validate(
            {
                "vendor_name": found("Atlas Office Supply Co."),
                "invoice_number": found("AOS-77109"),
                "invoice_date": found("2026-07-22"),
                "due_date": {"raw": None, "state": "missing"},
                "currency": found("USD"),
                "subtotal": found("$1,450.00"),
                "taxes": {
                    "state": "found",
                    "items": [{"label": found("Sales tax"), "rate": found("8.25%"), "amount": found("$119.63")}],
                },
                "total": found("$1,569.63"),
                "line_items": {
                    "state": "found",
                    "items": [
                        line("Ergonomic task chair", "5", "$180.00", "$900.00", "ST-240"),
                        line("Height-adjustable desk stand", "2", "$210.00", "$420.00", "DS-118"),
                    ],
                },
            }
        )
    )


def confidences(invoice: Invoice) -> dict[str, Confidence]:
    return {path: field.confidence for path, field in invoice.fields()}


def test_no_issues_is_approved_and_all_high():
    result = decide(atlas(), [])

    assert result.status is Status.APPROVED
    assert result.issues == []
    assert set(confidences(result).values()) == {Confidence.HIGH}


def test_missing_optional_field_stays_high():
    result = decide(atlas(), [])

    assert result.due_date.value is None
    assert result.due_date.confidence is Confidence.HIGH


def test_issue_on_one_field_makes_only_that_field_low():
    issue = Issue(field="total", reason="Sonnet read '$1,569.63', Haiku read '$1,596.63'.")

    result = decide(atlas(), [issue])

    assert result.status is Status.NEEDS_REVIEW
    assert result.issues == [issue]
    low = [path for path, confidence in confidences(result).items() if confidence is Confidence.LOW]
    assert low == ["total"]


def test_issue_on_a_row_field():
    result = decide(atlas(), [Issue(field="line_items[1].amount", reason="x")])

    low = [path for path, confidence in confidences(result).items() if confidence is Confidence.LOW]
    assert low == ["line_items[1].amount"]


def test_issue_on_a_list_makes_every_row_field_low():
    result = decide(atlas(), [Issue(field="line_items", reason="3 rows vs 2 rows")])

    low = [path for path, confidence in confidences(result).items() if confidence is Confidence.LOW]
    assert low == [
        "line_items[0].item_code", "line_items[0].description", "line_items[0].quantity",
        "line_items[0].unit_price", "line_items[0].amount",
        "line_items[1].item_code", "line_items[1].description", "line_items[1].quantity",
        "line_items[1].unit_price", "line_items[1].amount",
    ]
    assert result.taxes.items[0].amount.confidence is Confidence.HIGH


def test_issue_matches_whole_names_only():
    # "tax" is not "taxes": a plain prefix match would wrongly mark "taxes[0].amount".
    result = decide(atlas(), [Issue(field="tax", reason="x")])

    assert result.taxes.items[0].amount.confidence is Confidence.HIGH


def test_issue_naming_no_field_still_needs_review():
    invoice = atlas()
    invoice.line_items.items = []

    result = decide(invoice, [Issue(field="line_items", reason="Marked unreadable.")])

    assert result.status is Status.NEEDS_REVIEW
    assert set(confidences(result).values()) == {Confidence.HIGH}


def test_input_is_not_changed():
    invoice = atlas()

    decide(invoice, [Issue(field="total", reason="x")])

    assert invoice.total.confidence is None
    assert invoice.status is Status.NEEDS_REVIEW  # the schema's safe default
    assert invoice.issues == []


def test_reviewed_stays_false():
    assert decide(atlas(), []).reviewed is False
