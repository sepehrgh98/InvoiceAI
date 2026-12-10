"""Tests for invoiceai/core/compare.py. No API calls."""

from decimal import Decimal

from invoiceai.core.compare import compare
from invoiceai.core.normalize import normalize_invoice
from invoiceai.models import Invoice, State

SONNET = "claude-sonnet-5-5"
HAIKU = "claude-haiku-5-5"


def found(raw: str) -> dict:
    return {"raw": raw, "state": "found"}


def missing() -> dict:
    return {"raw": None, "state": "missing"}


def line(description: str, quantity: str, unit_price: str, amount: str, item_code: str | None = None) -> dict:
    return {
        "item_code": found(item_code) if item_code else {"raw": None, "state": "missing"},
        "description": found(description),
        "quantity": found(quantity),
        "unit_price": found(unit_price),
        "amount": found(amount),
    }


def atlas(**changes) -> Invoice:
    """Atlas Office as a model would read it, normalized. `changes` replace top-level keys."""
    data = {
        "vendor_name": found("Atlas Office Supply Co."),
        "invoice_number": found("AOS-77109"),
        "invoice_date": found("2026-07-22"),
        "due_date": missing(),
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
                line("USB-C cable bundle", "5", "$26.00", "$130.00", "CB-025"),
            ],
        },
    }
    data.update(changes)
    return normalize_invoice(Invoice.model_validate(data))


def test_identical_readings_agree():
    merged, issues = compare(atlas(), atlas(), SONNET, HAIKU)

    assert issues == []
    assert merged.total.value == Decimal("1569.63")
    assert merged.line_items.items[2].amount.value == Decimal("130.00")


def test_different_invoice_number_shows_both_readings():
    merged, issues = compare(atlas(), atlas(invoice_number=found("AOS-77190")), SONNET, HAIKU)

    assert len(issues) == 1
    assert issues[0].field == "invoice_number"
    assert issues[0].reason == "claude-sonnet-5-5 read 'AOS-77109', claude-haiku-5-5 read 'AOS-77190'."
    assert merged.invoice_number.value is None
    assert merged.invoice_number.raw == "AOS-77109"  # text of the main reader is kept


def test_text_ignores_case_spaces_and_punctuation():
    _, issues = compare(atlas(), atlas(invoice_number=found("aos 77109")), SONNET, HAIKU)

    assert issues == []


def test_amounts_compare_by_value_not_text():
    _, issues = compare(atlas(), atlas(total=found("1569.63 USD")), SONNET, HAIKU)

    assert issues == []


def test_both_missing_agree():
    merged, issues = compare(atlas(), atlas(), SONNET, HAIKU)

    assert issues == []
    assert merged.due_date.state is State.MISSING


def test_found_versus_missing_disagrees():
    _, issues = compare(atlas(), atlas(total=missing()), SONNET, HAIKU)

    assert len(issues) == 1
    assert issues[0].field == "total"
    assert issues[0].reason == "claude-sonnet-5-5 read '$1,569.63', claude-haiku-5-5 read missing."


def test_both_unreadable_agree():
    unreadable = {"raw": None, "state": "unreadable"}
    _, issues = compare(atlas(total=unreadable), atlas(total=unreadable), SONNET, HAIKU)

    assert issues == []  # flagged later by the unreadable check


def test_same_unclear_text_agrees():
    unclear = found("03/04/2026")
    merged, issues = compare(atlas(invoice_date=unclear), atlas(invoice_date=unclear), SONNET, HAIKU)

    assert issues == []  # flagged later by the ambiguous-format check
    assert merged.invoice_date.value is None


def test_converted_versus_unconverted_disagrees():
    _, issues = compare(atlas(), atlas(invoice_date=found("07/22/26")), SONNET, HAIKU)

    assert [issue.field for issue in issues] == ["invoice_date"]


def test_one_wrong_line_amount_points_at_the_row():
    other = atlas()
    other.line_items.items[0].amount.value = Decimal("990.00")
    other.line_items.items[0].amount.raw = "$990.00"

    merged, issues = compare(atlas(), other, SONNET, HAIKU)

    assert [issue.field for issue in issues] == ["line_items[0].amount"]
    assert merged.line_items.items[0].amount.value is None
    assert merged.line_items.items[1].amount.value == Decimal("420.00")


def test_different_row_count_is_one_issue_and_empties_the_list():
    short = atlas()
    short.line_items.items.pop()

    merged, issues = compare(atlas(), short, SONNET, HAIKU)

    assert len(issues) == 1
    assert issues[0].field == "line_items"
    assert issues[0].reason == "claude-sonnet-5-5 read 3 rows, claude-haiku-5-5 read 2 rows."
    assert all(item.amount.value is None for item in merged.line_items.items)


def test_list_found_versus_missing_disagrees():
    no_taxes = atlas(taxes={"state": "missing", "items": []})

    _, issues = compare(atlas(), no_taxes, SONNET, HAIKU)

    assert issues[0].field == "taxes"
    assert issues[0].reason == "claude-sonnet-5-5 read 1 row, claude-haiku-5-5 read missing."


def test_inputs_are_not_changed():
    first, second = atlas(), atlas(invoice_number=found("AOS-77190"))

    compare(first, second, SONNET, HAIKU)

    assert first.invoice_number.value == "AOS-77109"
    assert second.invoice_number.value == "AOS-77190"


def test_different_item_code_points_at_the_row():
    other = atlas()
    other.line_items.items[1].item_code.raw = "DS-181"
    other.line_items.items[1].item_code.value = "DS-181"

    _, issues = compare(atlas(), other, SONNET, HAIKU)

    assert [issue.field for issue in issues] == ["line_items[1].item_code"]
