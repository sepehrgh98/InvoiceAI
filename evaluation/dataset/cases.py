"""The 40 silver cases: what each generated invoice must test.

Code fixes everything a case is about (currency, formats, labels, layout, the
planted mistake), so coverage does not depend on the LLM. The LLM only writes
the content: names, items, dates and amounts.

Kind A (25): tricky but correct, expected approved.
Kind B (15): exactly one thing wrong, expected needs review.
"""

from dataclasses import dataclass, field
from typing import Literal

from evaluation.dataset.spec import Presentation
from invoiceai.models import Status

# The symbol printed before amounts, per currency.
SYMBOLS = {"USD": "$", "CAD": "$", "EUR": "€", "GBP": "£", "CHF": "CHF ", "JPY": "¥"}
TEMPLATES = ("classic", "modern", "compact")
# The vendor's line of business, given to the LLM by turn so the invoices do not all look alike.
BUSINESSES = (
    "commercial printing", "IT consulting", "event catering", "industrial cleaning", "veterinary supplies",
    "architecture services", "solar panel installation", "translation services", "wholesale bakery",
    "event lighting rental", "freight forwarding", "dental laboratory", "landscaping", "software licences",
    "medical uniforms", "coffee roasting", "legal services", "vehicle fleet maintenance",
    "laboratory glassware", "furniture upholstery",
)


# Decision 43: one mark before three digits ("$1,234") now means thousands, so this planted
# "mistake" reads as the correct value. B07 keeps its printed text and is expected approved.
NO_LONGER_A_PROBLEM = {"unclear_amount"}

@dataclass(frozen=True)
class Planted:
    """One kind of planted mistake (kind B)."""

    rule: str | None  # the validator rule that must fail exactly once; None if the mistake is in the printing
    instruction: str  # told to the LLM
    presentation: dict = field(default_factory=dict)  # printing changes that make the mistake


PLANTED = {
    "bad_line_amount": Planted(
        "line_math",
        "Exactly one line amount must NOT equal quantity x unit price; make it off by at least 1.00. "
        "The subtotal is the sum of the line amounts as you write them. Taxes and total are correct.",
    ),
    "bad_subtotal": Planted(
        "line_sum",
        "The subtotal must NOT equal the sum of the line amounts; make it off by at least 1.00. "
        "Every line is correct. Taxes are computed on the subtotal as you write it, and the total is correct for it.",
    ),
    "bad_tax_amount": Planted(
        "tax_math",
        "Exactly one tax amount must NOT equal rate x subtotal; make it off by at least 1.00. "
        "Print a rate on every tax row. The total is the subtotal plus the tax amounts as you write them.",
    ),
    "bad_total": Planted(
        "total",
        "The total must NOT equal the subtotal plus the tax amounts; make it off by at least 1.00. Everything else is correct.",
    ),
    "unclear_date": Planted(
        None,
        "The invoice date must have a day from 1 to 12 that differs from the month (e.g. 2026-04-03), "
        "so it cannot be read with certainty as day/month or month/day. No due date. Everything else is correct.",
        {"date_format": "03/04/2026"},
    ),
    "bare_currency": Planted(
        None,
        "Everything is correct. (The currency code will not be printed, only a bare $ sign.)",
        {"currency_label": None, "amount_symbol": "$"},
    ),
    "unclear_amount": Planted(
        None,
        "The subtotal must be a whole number from 1000 to 999999, written with .00 (e.g. 4250.00); "
        "it will be printed without decimals, like 4,250. Everything else is correct.",
        {"whole_amounts": ["subtotal"]},
    ),
    "missing_invoice_number": Planted(
        "required_invoice_number", "The invoice has no invoice number: set it to null. Everything else is correct."
    ),
    "missing_vendor_name": Planted(
        "required_vendor_name",
        "The invoice has no vendor name: set it to null (the address is still printed). Everything else is correct.",
    ),
    "due_before_invoice": Planted(
        "dates", "The due date must be 1 to 60 days BEFORE the invoice date. Everything else is correct."
    ),
    "currency_clash": Planted(
        None, "Everything is correct. (The amounts will be printed with a symbol that does not match the currency.)"
    ),
}


@dataclass(frozen=True)
class Case:
    case_id: str  # "A01" ... "B15"
    title: str
    brief: str = ""  # extra instructions for the LLM
    currency: str = "USD"
    presentation: dict = field(default_factory=dict)  # overrides of the default Presentation
    planted: str | None = None  # a key of PLANTED, for kind B
    line_rows: tuple[int, int] = (1, 6)  # allowed number of line items, min and max
    tax_rows: tuple[int, int] = (0, 2)  # allowed number of tax rows, min and max
    due_date: Literal["any", "printed", "absent"] = "any"

    @property
    def kind(self) -> Literal["A", "B"]:
        return "B" if self.planted else "A"

    @property
    def expected_status(self) -> Status:
        if self.planted in NO_LONGER_A_PROBLEM:
            return Status.APPROVED
        return Status.NEEDS_REVIEW if self.planted else Status.APPROVED

    def build_presentation(self, index: int) -> Presentation:
        """Defaults for the currency, a template by turn, then the case's and the planted mistake's changes."""
        settings = {
            "template": TEMPLATES[index % len(TEMPLATES)],
            "currency_label": self.currency,
            "amount_symbol": SYMBOLS[self.currency],
        }
        settings.update(self.presentation)
        if self.planted:
            settings.update(PLANTED[self.planted].presentation)
        return Presentation(**settings)


CASES = [
    # --- Kind A: tricky but correct -------------------------------------------
    Case("A01", "currency CAD", currency="CAD"),
    Case("A02", "currency EUR", currency="EUR"),
    Case("A03", "currency GBP", currency="GBP"),
    Case("A04", "currency CHF", currency="CHF"),
    Case("A05", "currency JPY (no cents)", "All amounts are whole yen: write them without decimals, e.g. 125000.",
         currency="JPY"),
    Case("A06", "number format 1.234,56", currency="EUR", presentation={"number_format": "1.234,56"},
         brief="Use amounts above 1,000 so the thousands separator shows."),
    Case("A07", "number format 1 234,56", currency="EUR", presentation={"number_format": "1 234,56"},
         brief="Use amounts above 1,000 so the thousands separator shows."),
    Case("A08", "number format 1,234.56 with large amounts",
         brief="Use a total above 100,000 so several thousands separators show."),
    Case("A09", "date format 22.07.2026", presentation={"date_format": "22.07.2026"}, due_date="printed",
         brief="Use an invoice day above 12, so the date is not ambiguous."),
    Case("A10", "date format July 22, 2026", presentation={"date_format": "July 22, 2026"}, due_date="printed"),
    Case("A11", "date format 22 Jul 2026", presentation={"date_format": "22 Jul 2026"}, due_date="printed"),
    Case("A12", "two taxes", currency="CAD", tax_rows=(2, 2),
         brief="Two tax rows, such as federal and provincial sales tax, both computed on the subtotal."),
    Case("A13", "zero tax", tax_rows=(1, 1), brief="One tax row with rate 0 and amount 0.00 (e.g. tax-exempt)."),
    Case("A14", "no tax line", tax_rows=(0, 0), brief="No tax at all: the total equals the subtotal."),
    Case("A15", "no line items", line_rows=(0, 0),
         brief="No line-item table: a single service described in a sentence is not a line item. Print the subtotal."),
    Case("A16", "one line item", line_rows=(1, 1)),
    Case("A17", "long table, 15+ rows", line_rows=(15, 20)),
    Case("A18", "quantities with units", presentation={"quantity_unit": "hrs"}, line_rows=(2, 5),
         brief="Services billed by the hour; quantities may have one decimal, e.g. 7.5."),
    Case("A19", "labels Bill No. and Amount Due", presentation={"labels": {"invoice_number": "Bill No.", "total": "Amount Due"}}),
    Case("A20", "labels Invoice ID, Issue date, Net amount, Balance due",
         presentation={"labels": {"invoice_number": "Invoice ID", "invoice_date": "Issue date",
                                  "subtotal": "Net amount", "total": "Balance due"}}),
    Case("A21", "different font", presentation={"font": "Georgia", "template": "modern"}),
    Case("A22", "totals at the top", presentation={"totals_on_top": True, "template": "compact"}),
    Case("A23", "two pages", presentation={"pages": 2}, line_rows=(28, 35)),
    Case("A24", "no due date", due_date="absent", brief="No due date and no payment terms are printed."),
    Case("A25", "only Net 30 printed", presentation={"payment_terms": "Net 30"}, due_date="absent",
         brief="Payment terms Net 30 are printed, but no due date."),
    # --- Kind B: exactly one thing wrong ----------------------------------------
    Case("B01", "bad line amount", planted="bad_line_amount", line_rows=(2, 6)),
    Case("B02", "bad subtotal", planted="bad_subtotal", line_rows=(2, 6)),
    Case("B03", "bad tax amount", planted="bad_tax_amount", tax_rows=(1, 2)),
    Case("B04", "bad total", planted="bad_total"),
    Case("B05", "unclear date 03/04/2026", planted="unclear_date", due_date="absent"),
    Case("B06", "bare $ with no currency code", planted="bare_currency"),
    Case("B07", "unclear amount 1,234", planted="unclear_amount"),
    Case("B08", "no invoice number", planted="missing_invoice_number"),
    Case("B09", "no invoice number, other layout", planted="missing_invoice_number", presentation={"template": "modern"}),
    Case("B10", "no vendor name", planted="missing_vendor_name"),
    Case("B11", "due date before invoice date", planted="due_before_invoice", due_date="printed"),
    Case("B12", "due date before invoice date, long date format", planted="due_before_invoice", due_date="printed",
         presentation={"date_format": "July 22, 2026"}),
    Case("B13", "€ printed, invoice in USD", planted="currency_clash",
         presentation={"currency_label": "USD", "amount_symbol": "€"}),
    Case("B14", "£ printed, invoice in EUR", planted="currency_clash", currency="EUR",
         presentation={"currency_label": "EUR", "amount_symbol": "£"}),
    Case("B15", "€ printed, invoice in CAD", planted="currency_clash", currency="CAD",
         presentation={"currency_label": "CAD", "amount_symbol": "€"}),
]
