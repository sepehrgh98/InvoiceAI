"""The answer key: the correct, normalized values for one invoice, written by a person
(golden set) or taken from the generated spec (silver set).

Same field names and value types as the pipeline output, but values only: no raw
text, state or confidence. `None` means the field is not on the invoice; an empty
list means the invoice has no tax rows or no line items. Unknown keys are an
error, so a typo in a hand-written key fails when it is loaded.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

from invoiceai.models import Status, Strict


class TaxKey(Strict):
    label: str | None
    rate: Decimal | None  # percent, e.g. 8.25 for "8.25%"
    amount: Decimal | None


class LineItemKey(Strict):
    item_code: str | None
    description: str | None
    quantity: Decimal | None
    unit_price: Decimal | None
    amount: Decimal | None


class AnswerKey(Strict):
    """What a perfect reading of one invoice would give, and where it should end up."""

    file: str  # the invoice file name, e.g. "02_atlas_office_invoice_sample.png"
    expected_status: Status  # approved for a clean invoice, needs_review for a broken one
    note: str = ""  # what was planted in a broken copy, e.g. "total changed to 1,579.63"

    vendor_name: str | None
    invoice_number: str | None
    invoice_date: date | None
    due_date: date | None
    currency: str | None  # ISO code, e.g. "USD"
    subtotal: Decimal | None
    taxes: list[TaxKey]
    total: Decimal | None
    line_items: list[LineItemKey]


def load_key(path: Path) -> AnswerKey:
    """Read one answer key from a JSON file. Raises pydantic.ValidationError if it is malformed."""
    return AnswerKey.model_validate_json(Path(path).read_text(encoding="utf-8"))


def save_key(key: AnswerKey, path: Path) -> None:
    """Write one answer key as JSON. Amounts are written as strings, so they stay exact."""
    Path(path).write_text(key.model_dump_json(indent=2) + "\n", encoding="utf-8")
