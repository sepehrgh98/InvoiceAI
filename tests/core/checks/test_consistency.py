"""Tests for invoiceai/core/checks/consistency.py. No API calls."""

from invoiceai.core.checks.consistency import CurrencyMatch


def test_samples_pass(samples):
    # Maple prints "$" with CAD: a dollar symbol fits every dollar currency.
    for invoice in samples:
        assert CurrencyMatch().run(invoice) == []


def test_euro_symbol_with_usd(atlas):
    atlas.total.raw = "€1,569.63"

    issues = CurrencyMatch().run(atlas)

    assert [issue.field for issue in issues] == ["currency"]
    assert issues[0].reason == "Amounts show '€', but the currency is USD."


def test_one_issue_per_conflicting_mark(nordlicht):
    nordlicht.subtotal.raw = "$980.00"
    nordlicht.total.raw = "$1,176.00"

    issues = CurrencyMatch().run(nordlicht)

    assert len(issues) == 1
    assert issues[0].reason == "Amounts show '$', but the currency is EUR."


def test_code_on_an_amount_must_match(atlas):
    atlas.total.raw = "1,569.63 CAD"

    issues = CurrencyMatch().run(atlas)

    assert issues[0].reason == "Amounts show 'CAD', but the currency is USD."


def test_matching_code_on_an_amount_is_fine(atlas):
    atlas.total.raw = "1,569.63 USD"

    assert CurrencyMatch().run(atlas) == []


def test_skips_without_currency(atlas):
    atlas.currency.value = None
    atlas.total.raw = "€1,569.63"

    assert CurrencyMatch().run(atlas) == []
