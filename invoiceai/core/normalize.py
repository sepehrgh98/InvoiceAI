"""Turn printed text into typed values. Pure functions: no files, no API calls.

The rule everywhere: if a value cannot be converted with certainty, return None.
Never guess. A None value is flagged later by the ambiguous-format check.
"""

import re
from datetime import date
from decimal import Decimal

from invoiceai.models import Field, Invoice, State

# A number: digit groups joined by . , ' or a space. "1,450.00", "1.234,56", "1 234".
NUMBER = re.compile(r"\d+(?:[.,'   ]\d+)*")
SEPARATOR = re.compile(r"([.,'   ])")

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

# Common ISO 4217 codes. A real but unlisted code goes to review: the safe side.
CURRENCY_CODES = {
    "USD", "EUR", "GBP", "CAD", "AUD", "NZD", "CHF", "JPY", "CNY", "HKD", "SGD",
    "INR", "KRW", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "TRY", "MXN", "BRL",
    "ZAR", "AED", "SAR", "ILS",
}

# Symbols with exactly one meaning. "$" and "¥" are missing on purpose: ambiguous.
CURRENCY_SYMBOLS = {
    "€": "EUR", "£": "GBP", "₹": "INR", "₩": "KRW", "₺": "TRY",
    "US$": "USD", "C$": "CAD", "CA$": "CAD", "A$": "AUD", "AU$": "AUD", "NZ$": "NZD",
}


# --- Numbers -----------------------------------------------------------------


def parse_amount(raw: str) -> Decimal | None:
    """Money or a quantity. "$1,450.00" -> 1450.00, "4 hrs" -> 4, "¥30,600" -> 30600."""
    return _parse_number(raw, single_mark_is_decimal=False)


def parse_percent(raw: str) -> Decimal | None:
    """A rate as a percent number. "8.25%" -> 8.25, "9.975%" -> 9.975."""
    # No rate is thousands of percent, so one mark is always the decimal mark.
    return _parse_number(raw, single_mark_is_decimal=True)


def _parse_number(raw: str, single_mark_is_decimal: bool) -> Decimal | None:
    tokens = NUMBER.findall(raw)
    if len(tokens) != 1:  # no number, or several: we do not know which is meant
        return None
    token = tokens[0]
    before = raw[: raw.index(token)]
    sign = "-" if ("-" in before or "−" in before) else ""

    parts = SEPARATOR.split(token)
    groups, seps = parts[0::2], parts[1::2]

    decimal_mark = _find_decimal_mark(groups, seps, single_mark_is_decimal)
    if decimal_mark == "ambiguous":
        return None
    if decimal_mark:
        if decimal_mark in seps[:-1]:  # the decimal mark may appear only once
            return None
        whole, fraction = groups[:-1], groups[-1]
    else:
        whole, fraction = groups, ""

    if not _thousands_groups_ok(whole):
        return None
    text = sign + "".join(whole) + ("." + fraction if fraction else "")
    return Decimal(text)


def _find_decimal_mark(groups: list[str], seps: list[str], single_mark_is_decimal: bool) -> str | None:
    """Return "." or "," for the decimal mark, None if there is none, or "ambiguous".

    One mark followed by exactly three digits ("1,234", "¥30,600") is read as thousands.
    Printed money almost never has three decimals, and if a quantity such as a German
    "1,250" (1.25) is read as 1250, the line, subtotal and total checks no longer add up.
    """
    if not seps or seps[-1] not in ".,":
        return None  # no separator, or the last one is a space or ': whole number
    last = seps[-1]
    other = "," if last == "." else "."
    if other in seps:
        return last  # both marks used: "1.234,56" -> the last one is the decimal mark
    if seps.count(last) > 1:
        return None  # same mark repeated: "1,234,567" -> thousands
    # Exactly one mark from here on.
    if single_mark_is_decimal or len(groups[-1]) != 3 or groups[0] == "0":
        return last  # "12,5", "1450.00", "0.125"
    return None  # "1,234", "¥30,600": thousands


def _thousands_groups_ok(groups: list[str]) -> bool:
    """'1', '234', '567' is fine; '12', '34' is not. First group 1-3 digits, then exactly 3."""
    if len(groups) == 1:
        return True
    return 1 <= len(groups[0]) <= 3 and all(len(g) == 3 for g in groups[1:])


# --- Dates -------------------------------------------------------------------


def parse_date(raw: str) -> date | None:
    """ "2026-07-22", "22.07.2026", "Jul 22, 2026", "22 July 2026" -> 2026-07-22.

    Slash or dash dates like "03/04/2026" are read only when the order is certain:
    one number is above 12, or both numbers are equal. Otherwise None.
    """
    text = clean_text(raw)
    if text is None:
        return None

    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text):  # ISO
        year, month, day = m.groups()
        return _make_date(year, month, day)

    if m := re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text):  # dots: always day first
        day, month, year = m.groups()
        return _make_date(year, month, day)

    if m := re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", text):
        first, second, year = int(m[1]), int(m[2]), m[3]
        if first > 12 or first == second:
            return _make_date(year, second, first)  # day first
        if second > 12:
            return _make_date(year, first, second)  # month first
        return None  # "03/04/2026": March 4 or April 3?

    if m := re.fullmatch(r"([A-Za-z]+)\.? (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})", text):  # Jul 22, 2026
        name, day, year = m.groups()
        return _make_date(year, MONTHS.get(name.lower()), day)

    if m := re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? ([A-Za-z]+)\.?,? (\d{4})", text):  # 22 July 2026
        day, name, year = m.groups()
        return _make_date(year, MONTHS.get(name.lower()), day)

    return None


def _make_date(year, month, day) -> date | None:
    """Build a date; None if the month name was unknown or the date does not exist."""
    if month is None:
        return None
    try:
        return date(int(year), int(month), int(day))
    except ValueError:  # e.g. 2026-02-30
        return None


# --- Currency ----------------------------------------------------------------


def parse_currency(raw: str) -> str | None:
    """ "USD" -> "USD", "€" -> "EUR", "$" -> None (USD, CAD, AUD...?)."""
    text = raw.strip().upper()
    codes = set(re.findall(r"\b[A-Z]{3}\b", text)) & CURRENCY_CODES
    if len(codes) == 1:
        return codes.pop()
    if len(codes) > 1:
        return None  # two different codes: we do not know which
    return CURRENCY_SYMBOLS.get(text)


# --- Text --------------------------------------------------------------------


def clean_text(raw: str) -> str | None:
    """Trim and collapse whitespace. "  Atlas   Office " -> "Atlas Office"."""
    text = " ".join(raw.split())
    return text or None


def text_key(raw: str) -> str:
    """A key for comparing two readings: lower case, letters and digits only.

    "AOS-77109" and "aos 77109" give the same key. Used only to compare, never stored.
    """
    return re.sub(r"[\W_]+", "", raw.lower())


# --- Whole invoice -----------------------------------------------------------


def normalize_invoice(invoice: Invoice) -> Invoice:
    """Return a copy of one model's reading with every `value` filled in.

    The input is not changed. A value is filled only when the field's state is
    `found`; otherwise it stays None.
    """
    result = invoice.model_copy(deep=True)

    _fill(result.vendor_name, clean_text)
    _fill(result.invoice_number, clean_text)
    _fill(result.invoice_date, parse_date)
    _fill(result.due_date, parse_date)
    _fill(result.currency, parse_currency)
    _fill(result.subtotal, parse_amount)
    _fill(result.total, parse_amount)

    for tax in result.taxes.items:
        _fill(tax.label, clean_text)
        _fill(tax.rate, parse_percent)
        _fill(tax.amount, parse_amount)

    for item in result.line_items.items:
        _fill(item.item_code, clean_text)
        _fill(item.description, clean_text)
        _fill(item.quantity, parse_amount)
        _fill(item.unit_price, parse_amount)
        _fill(item.amount, parse_amount)

    return result


def _fill(field: Field, parse) -> None:
    """Set field.value from field.raw with the given parse function."""
    if field.state is State.FOUND and field.raw is not None:
        field.value = parse(field.raw)
    else:
        field.value = None
