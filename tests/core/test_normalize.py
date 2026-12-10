"""Tests for invoiceai/core/normalize.py. No API calls."""

from datetime import date
from decimal import Decimal

import pytest

from invoiceai.core.normalize import (
    clean_text,
    normalize_invoice,
    parse_amount,
    parse_currency,
    parse_date,
    parse_percent,
    text_key,
)
from invoiceai.models import Invoice, State


# --- Amounts -----------------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [
        # From the samples
        ("$1,650.00", "1650.00"),
        ("$2,816.89", "2816.89"),
        ("$122.50", "122.50"),
        ("€1,176.00", "1176.00"),
        ("€980.00", "980.00"),
        ("1", "1"),
        ("4 hrs", "4"),
        # Other styles
        ("1.234,56 €", "1234.56"),  # German
        ("1'234.56", "1234.56"),  # Swiss
        ("1 234,56", "1234.56"),  # French
        ("1,234,567", "1234567"),  # repeated mark: thousands
        ("12,5", "12.5"),  # one mark, not 3 digits after: decimal
        ("0.125", "0.125"),  # starts with 0: decimal
        ("USD 1,450.00", "1450.00"),
        ("-$50.00", "-50.00"),
        ("$-50.00", "-50.00"),
    ],
)
def test_parse_amount(raw, expected):
    assert parse_amount(raw) == Decimal(expected)


@pytest.mark.parametrize("raw, expected", [("1,234", "1234"), ("1.234", "1234"), ("¥30,600", "30600"), ("$1,250", "1250")])
def test_one_mark_before_three_digits_is_thousands(raw, expected):
    assert str(parse_amount(raw)) == expected


def test_parse_amount_keeps_printed_decimals():
    assert str(parse_amount("$1,450.00")) == "1450.00"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "n/a",
        "2 x 10.00",  # two numbers
        "1,23,4",  # bad grouping
        "1.234.5",  # bad grouping
        "1,234.567,89",  # decimal mark twice
    ],
)
def test_parse_amount_returns_none_when_unsure(raw):
    assert parse_amount(raw) is None


# --- Percents ----------------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("5%", "5"),
        ("8.25%", "8.25"),
        ("9.975%", "9.975"),  # Maple's QST: one mark + 3 digits, still a decimal here
        ("20%", "20"),
        ("19,6 %", "19.6"),
        ("(5%)", "5"),
    ],
)
def test_parse_percent(raw, expected):
    assert parse_percent(raw) == Decimal(expected)


def test_parse_percent_returns_none_for_text():
    assert parse_percent("exempt") is None


# --- Dates -------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    [
        "2026-07-22",
        "22.07.2026",
        "22/07/2026",  # 22 > 12: day first
        "07/22/2026",  # 22 > 12: month first
        "22-07-2026",
        "Jul 22, 2026",
        "July 22 2026",
        "Jul. 22nd, 2026",
        "22 July 2026",
        "22 Jul 2026",
        "  2026-07-22 ",
    ],
)
def test_parse_date(raw):
    assert parse_date(raw) == date(2026, 7, 22)


def test_parse_date_both_numbers_equal():
    assert parse_date("05/05/2026") == date(2026, 5, 5)


def test_parse_date_dots_are_day_first():
    assert parse_date("03.04.2026") == date(2026, 4, 3)


@pytest.mark.parametrize(
    "raw",
    [
        "03/04/2026",  # March 4 or April 3?
        "2026-02-30",  # no such day
        "22.07.26",  # two-digit year
        "Junk 22, 2026",  # not a month
        "next Friday",
        "",
    ],
)
def test_parse_date_returns_none_when_unsure(raw):
    assert parse_date(raw) is None


# --- Currency ----------------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("CAD", "CAD"),
        ("USD", "USD"),
        ("EUR", "EUR"),
        ("eur", "EUR"),
        ("€", "EUR"),
        ("£", "GBP"),
        ("US$", "USD"),
        ("USD ($)", "USD"),
    ],
)
def test_parse_currency(raw, expected):
    assert parse_currency(raw) == expected


@pytest.mark.parametrize("raw", ["$", "¥", "INC", "USD / EUR", "dollars", ""])
def test_parse_currency_returns_none_when_unsure(raw):
    assert parse_currency(raw) is None


# --- Text --------------------------------------------------------------------


def test_clean_text():
    assert clean_text("  Atlas   Office\nSupply Co. ") == "Atlas Office Supply Co."
    assert clean_text("   ") is None


def test_text_key():
    assert text_key("AOS-77109") == text_key("aos 77109") == "aos77109"
    assert text_key("René-Lévesque") == "renélévesque"
    assert text_key("AOS-77109") != text_key("AOS-77190")


# --- Whole invoice -----------------------------------------------------------


def found(raw: str) -> dict:
    return {"raw": raw, "state": "found"}


def missing() -> dict:
    return {"raw": None, "state": "missing"}


def maple_reading() -> Invoice:
    """Maple Tech as a model would read it."""
    return Invoice.model_validate(
        {
            "vendor_name": found("MAPLE TECH SOLUTIONS INC."),
            "invoice_number": found("INV-2026-0842"),
            "invoice_date": found("2026-07-15"),
            "due_date": found("2026-08-14"),
            "currency": found("CAD"),
            "subtotal": found("$2,450.00"),
            "taxes": {
                "state": "found",
                "items": [
                    {"label": found("GST"), "rate": found("5%"), "amount": found("$122.50")},
                    {"label": found("QST"), "rate": found("9.975%"), "amount": found("$244.39")},
                ],
            },
            "total": found("$2,816.89"),
            "line_items": {
                "state": "found",
                "items": [
                    {
                        "item_code": {"raw": None, "state": "missing"},
                        "description": found("Secure data migration service"),
                        "quantity": found("4 hrs"),
                        "unit_price": found("$150.00"),
                        "amount": found("$600.00"),
                    },
                ],
            },
        }
    )


def test_normalize_invoice_fills_every_value():
    result = normalize_invoice(maple_reading())

    assert result.vendor_name.value == "MAPLE TECH SOLUTIONS INC."
    assert result.invoice_number.value == "INV-2026-0842"
    assert result.invoice_date.value == date(2026, 7, 15)
    assert result.due_date.value == date(2026, 8, 14)
    assert result.currency.value == "CAD"
    assert result.subtotal.value == Decimal("2450.00")
    assert result.total.value == Decimal("2816.89")
    assert result.taxes.items[1].rate.value == Decimal("9.975")
    assert result.taxes.items[1].amount.value == Decimal("244.39")
    assert result.line_items.items[0].quantity.value == Decimal("4")


def test_normalize_invoice_does_not_change_its_input():
    reading = maple_reading()
    normalize_invoice(reading)

    assert reading.total.value is None


def test_normalize_invoice_leaves_missing_fields_empty():
    reading = maple_reading()
    reading.due_date = reading.due_date.model_validate(missing())

    result = normalize_invoice(reading)

    assert result.due_date.state is State.MISSING
    assert result.due_date.value is None


def test_normalize_invoice_unsure_value_becomes_none():
    reading = maple_reading()
    reading.invoice_date.raw = "03/04/2026"

    result = normalize_invoice(reading)

    assert result.invoice_date.state is State.FOUND
    assert result.invoice_date.value is None
