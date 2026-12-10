"""A silver invoice spec: how to print one invoice, and what is printed on it.

Two parts, written by two authors:

    presentation  set by code from the case list: formats, labels, layout
    content       written by the LLM: names, dates, items and amounts, as plain text

`to_key` turns a spec into its answer key. The renderer prints the same content,
so the key is exact by construction.
"""

from typing import Literal

from evaluation.answer_key import AnswerKey, LineItemKey, TaxKey
from invoiceai.models import Status, Strict

NumberFormat = Literal["1,234.56", "1.234,56", "1 234,56"]
DateFormat = Literal["2026-07-22", "22.07.2026", "July 22, 2026", "22 Jul 2026", "03/04/2026"]


class Presentation(Strict):
    """How the invoice is printed. Set by the case in code, never by the LLM."""

    template: str = "classic"  # which HTML layout (commit 7)
    number_format: NumberFormat = "1,234.56"
    date_format: DateFormat = "2026-07-22"
    currency_label: str | None  # the currency printed in the header, e.g. "USD"; None: not printed
    amount_symbol: str  # printed before every amount, e.g. "$", "€", "CHF "; "" for none
    labels: dict[str, str] = {}  # label overrides, e.g. {"invoice_number": "Bill No."}
    payment_terms: str | None = None  # e.g. "Net 30", printed under the totals
    quantity_unit: str | None = None  # printed after each quantity, e.g. "hrs"
    totals_on_top: bool = False
    pages: Literal[1, 2] = 1
    font: str | None = None  # None: the template's own font; a case may set one, e.g. "Georgia"
    whole_amounts: list[str] = []  # fields printed without decimals, e.g. ["subtotal"] -> "1,234"


# --- What the LLM writes -----------------------------------------------------
# Every value is plain text or null, and every key is required: the LLM's JSON
# schema stays simple, and code converts and checks every value.


class TaxContent(Strict):
    label: str | None
    rate: str | None  # percent, e.g. "8.25"
    amount: str | None


class LineContent(Strict):
    item_code: str | None
    description: str | None
    quantity: str | None
    unit_price: str | None
    amount: str | None


class Content(Strict):
    """What is printed on the invoice. Amounts like "1450.00", dates like "2026-07-22"."""

    vendor_name: str | None
    vendor_address: str
    customer_name: str
    customer_address: str
    invoice_number: str | None
    invoice_date: str | None
    due_date: str | None
    subtotal: str | None
    taxes: list[TaxContent]
    total: str | None
    line_items: list[LineContent]


class Spec(Strict):
    """One silver invoice: its case, how it is printed, and what is printed."""

    case_id: str  # e.g. "A07"
    kind: Literal["A", "B"]  # A: tricky but correct; B: something is wrong
    title: str  # e.g. "currency JPY (no cents)"
    planted: str | None  # the planted mistake for kind B, e.g. "bad_total"
    expected_status: Status
    note: str  # copied into the answer key
    currency: str  # ISO code of the invoice, set by the case
    presentation: Presentation
    content: Content


def to_key(spec: Spec, file: str) -> AnswerKey:
    """The answer key for the rendered file. Raises pydantic.ValidationError if a value does not convert."""
    content = spec.content
    return AnswerKey(
        file=file,
        expected_status=spec.expected_status,
        note=spec.note,
        vendor_name=content.vendor_name,
        invoice_number=content.invoice_number,
        invoice_date=content.invoice_date,
        due_date=content.due_date,
        currency=spec.currency,
        subtotal=content.subtotal,
        taxes=[TaxKey(**tax.model_dump()) for tax in content.taxes],
        total=content.total,
        line_items=[LineItemKey(**line.model_dump()) for line in content.line_items],
    )
