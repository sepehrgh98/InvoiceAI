"""Tests for invoiceai/core/checks/dates.py. No API calls."""

from datetime import date

from invoiceai.core.checks.dates import Dates

TODAY = date(2026, 12, 10)


def test_samples_pass(samples):
    for invoice in samples:
        assert Dates(today=TODAY).run(invoice) == []


def test_due_date_before_invoice_date(maple):
    maple.due_date.value = date(2026, 7, 1)

    issues = Dates(today=TODAY).run(maple)

    assert [issue.field for issue in issues] == ["due_date"]
    assert issues[0].reason == "Due date 2026-07-01 is before the invoice date 2026-07-15."


def test_due_date_same_day_is_fine(maple):
    maple.due_date.value = date(2026, 7, 15)

    assert Dates(today=TODAY).run(maple) == []


def test_invoice_date_in_the_future(atlas):
    issues = Dates(today=date(2026, 7, 1)).run(atlas)

    assert [issue.field for issue in issues] == ["invoice_date"]
    assert issues[0].reason == "Invoice date 2026-07-22 is in the future."


def test_skips_without_dates(atlas):
    atlas.invoice_date.value = None

    assert Dates(today=date(2000, 1, 1)).run(atlas) == []


def test_uses_real_today_by_default(atlas):
    assert Dates().run(atlas) == []  # 2026-07-22 is in the past
