"""Tests for invoiceai/core/checks/arithmetic.py. No API calls."""

from decimal import Decimal

from invoiceai.core.checks.arithmetic import LineMath, LineSum, TaxMath, Total, close, to_cents
from invoiceai.models import State

ALL = (LineMath(), LineSum(), TaxMath(), Total())


def test_samples_pass(samples):
    for invoice in samples:
        for check in ALL:
            assert check.run(invoice) == [], check.name


def test_round_half_up():
    assert to_cents(Decimal("1450") * Decimal("8.25") / 100) == Decimal("119.63")  # Atlas: 119.625
    assert to_cents(Decimal("2450") * Decimal("9.975") / 100) == Decimal("244.39")  # Maple QST: 244.3875


def test_close_allows_one_cent():
    assert close(Decimal("10.00"), Decimal("10.01"))
    assert not close(Decimal("10.00"), Decimal("10.02"))


# --- Line math ---------------------------------------------------------------


def test_line_math_wrong_amount(atlas):
    atlas.line_items.items[0].amount.value = Decimal("950.00")

    issues = LineMath().run(atlas)

    assert [issue.field for issue in issues] == ["line_items[0].amount"]
    assert issues[0].reason == "Quantity 5 x unit price 180.00 = 900.00, but the line amount is 950.00."


def test_line_math_skips_row_without_values(atlas):
    atlas.line_items.items[0].quantity.value = None
    atlas.line_items.items[0].amount.value = Decimal("950.00")

    assert LineMath().run(atlas) == []


# --- Line sum ----------------------------------------------------------------


def test_line_sum_wrong_subtotal(atlas):
    atlas.subtotal.value = Decimal("1500.00")

    issues = LineSum().run(atlas)

    assert [issue.field for issue in issues] == ["subtotal"]
    assert issues[0].reason == "Line amounts add up to 1,450.00, but the subtotal is 1,500.00."


def test_line_sum_skips_without_line_items(nordlicht):
    nordlicht.subtotal.value = Decimal("1.00")

    assert LineSum().run(nordlicht) == []


def test_line_sum_skips_when_a_line_amount_is_empty(atlas):
    atlas.subtotal.value = Decimal("1500.00")
    atlas.line_items.items[2].amount.value = None

    assert LineSum().run(atlas) == []


# --- Tax math ----------------------------------------------------------------


def test_tax_math_allows_one_cent(maple):
    maple.taxes.items[1].amount.value = Decimal("244.38")

    assert TaxMath().run(maple) == []


def test_tax_math_clearly_wrong_tax(maple):
    maple.taxes.items[1].amount.value = Decimal("254.39")

    issues = TaxMath().run(maple)

    assert [issue.field for issue in issues] == ["taxes[1].amount"]
    assert issues[0].reason == "Subtotal 2,450.00 x 9.975% = 244.39, but the tax amount is 254.39."


def test_tax_math_skips_when_no_rate_is_printed(nordlicht):
    nordlicht.taxes.items[0].rate.value = None
    nordlicht.taxes.items[0].amount.value = Decimal("1.00")

    assert TaxMath().run(nordlicht) == []


# --- Total -------------------------------------------------------------------


def test_total_wrong(atlas):
    atlas.total.value = Decimal("1579.63")

    issues = Total().run(atlas)

    assert [issue.field for issue in issues] == ["total"]
    assert issues[0].reason == "Subtotal 1,450.00 + taxes 119.63 = 1,569.63, but the total is 1,579.63."


def test_total_with_no_taxes(nordlicht):
    nordlicht.taxes.state = State.MISSING
    nordlicht.taxes.items = []
    nordlicht.total.value = Decimal("980.00")

    assert Total().run(nordlicht) == []


def test_total_skips_when_a_tax_is_empty(atlas):
    atlas.taxes.items[0].amount.value = None
    atlas.total.value = Decimal("9999.00")

    assert Total().run(atlas) == []


def test_total_skips_when_taxes_unreadable(atlas):
    atlas.taxes.state = State.UNREADABLE
    atlas.total.value = Decimal("9999.00")

    assert Total().run(atlas) == []
