"""Check that the symbols printed on the amounts agree with the currency code."""

import re

from invoiceai.core.normalize import CURRENCY_CODES
from invoiceai.models import Invoice, Issue

# Which currencies each symbol can stand for. "$" is shared by many: Maple prints "$" with CAD.
SYMBOL_CURRENCIES = {
    "$": {"USD", "CAD", "AUD", "NZD", "SGD", "HKD", "MXN"},
    "€": {"EUR"},
    "£": {"GBP"},
    "¥": {"JPY", "CNY"},
    "₹": {"INR"},
    "₩": {"KRW"},
    "₺": {"TRY"},
}


class CurrencyMatch:
    """Every symbol or code printed on an amount must fit the currency (e.g. € only with EUR)."""

    name = "currency_match"

    def run(self, invoice: Invoice) -> list[Issue]:
        currency = invoice.currency.value
        if currency is None:
            return []
        conflicts: list[str] = []
        for raw in _amount_texts(invoice):
            for mark in _marks_in(raw):
                if not _fits(mark, currency) and mark not in conflicts:
                    conflicts.append(mark)
        return [
            Issue(field="currency", reason=f"Amounts show '{mark}', but the currency is {currency}.")
            for mark in conflicts
        ]


def _amount_texts(invoice: Invoice) -> list[str]:
    """The printed text of every money field."""
    fields = [invoice.subtotal, invoice.total]
    fields += [tax.amount for tax in invoice.taxes.items]
    for item in invoice.line_items.items:
        fields += [item.unit_price, item.amount]
    return [field.raw for field in fields if field.raw]


def _marks_in(raw: str) -> list[str]:
    """Currency symbols and known 3-letter codes in one printed amount."""
    symbols = [symbol for symbol in SYMBOL_CURRENCIES if symbol in raw]
    codes = [code for code in re.findall(r"\b[A-Z]{3}\b", raw.upper()) if code in CURRENCY_CODES]
    return symbols + codes


def _fits(mark: str, currency: str) -> bool:
    if mark in SYMBOL_CURRENCIES:
        return currency in SYMBOL_CURRENCIES[mark]
    return mark == currency
