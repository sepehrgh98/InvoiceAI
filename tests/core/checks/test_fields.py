"""Tests for invoiceai/core/checks/fields.py. No API calls."""

from invoiceai.core.checks.fields import AmbiguousFormat, RequiredFields, Unreadable
from invoiceai.models import Field, State


def test_samples_pass(samples):
    for invoice in samples:
        for check in (Unreadable(), RequiredFields(), AmbiguousFormat()):
            assert check.run(invoice) == [], check.name


# --- Unreadable --------------------------------------------------------------


def test_unreadable_field(atlas):
    atlas.total = Field(raw=None, state=State.UNREADABLE)

    issues = Unreadable().run(atlas)

    assert [issue.field for issue in issues] == ["total"]


def test_unreadable_row_field(maple):
    maple.line_items.items[1].quantity.state = State.UNREADABLE

    issues = Unreadable().run(maple)

    assert [issue.field for issue in issues] == ["line_items[1].quantity"]


def test_unreadable_list(nordlicht):
    nordlicht.line_items.state = State.UNREADABLE

    issues = Unreadable().run(nordlicht)

    assert [issue.field for issue in issues] == ["line_items"]


# --- Required fields ---------------------------------------------------------


def test_missing_required_field(atlas):
    atlas.invoice_number = Field(raw=None, state=State.MISSING)

    issues = RequiredFields().run(atlas)

    assert [issue.field for issue in issues] == ["invoice_number"]
    assert issues[0].reason == "Required field is missing from the invoice."


def test_missing_optional_field_is_fine(atlas):
    assert atlas.due_date.state is State.MISSING
    assert RequiredFields().run(atlas) == []


def test_unreadable_required_field_is_left_to_unreadable(atlas):
    atlas.total = Field(raw=None, state=State.UNREADABLE)

    assert RequiredFields().run(atlas) == []


# --- Ambiguous format --------------------------------------------------------


def test_ambiguous_date(atlas):
    atlas.invoice_date = Field(raw="03/04/2026", state=State.FOUND)

    issues = AmbiguousFormat().run(atlas)

    assert [issue.field for issue in issues] == ["invoice_date"]
    assert issues[0].reason == "'03/04/2026' is unclear: it could be day/month or month/day. Check the date on the invoice and type it."


def test_ambiguous_currency_symbol(atlas):
    atlas.currency = Field(raw="$", state=State.FOUND)

    issues = AmbiguousFormat().run(atlas)

    assert [issue.field for issue in issues] == ["currency"]


def test_ambiguous_row_amount(maple):
    maple.line_items.items[0].amount.raw = "1,650"

    issues = AmbiguousFormat().run(maple)

    assert [issue.field for issue in issues] == ["line_items[0].amount"]


def test_found_without_text(atlas):
    atlas.vendor_name = Field(raw=None, state=State.FOUND)

    issues = AmbiguousFormat().run(atlas)

    assert issues[0].reason == "Marked found, but no text was copied. Check the invoice and type the value."


def test_value_emptied_by_compare_is_not_ambiguous(atlas):
    atlas.total.value = None  # what compare does when the models disagree

    assert AmbiguousFormat().run(atlas) == []


def test_unclear_reasons_say_what_is_unclear_and_what_to_check():
    from invoiceai.core.checks.fields import explain_unclear

    assert explain_unclear("subtotal", "¥30,600") == (
        "'¥30,600' is unclear: the ',' could separate thousands (30600) or be a decimal point (30.600). "
        "Check the invoice and type the number without separators."
    )
    assert "3-letter code" in explain_unclear("currency", "$")
    assert "day/month or month/day" in explain_unclear("due_date", "03/04/2026")
    assert explain_unclear("line_items[1].quantity", "1.250").startswith("'1.250' is unclear: the '.' could separate thousands (1250)")
    assert explain_unclear("total", "abc") == "'abc' could not be read as a number. Check the invoice and type it."
