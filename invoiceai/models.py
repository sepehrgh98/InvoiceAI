"""The invoice schema, used from start to end.

The same classes describe what the model is asked to fill in and what every
output JSON looks like. The model fills only `raw` and `state`; our code fills
everything else. Keys that only code fills are marked `SkipJsonSchema`, so they
are left out of the JSON schema sent to the model.
"""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict
from pydantic import Field as SchemaInfo
from pydantic.json_schema import SkipJsonSchema

T = TypeVar("T")


class State(str, Enum):
    """What the model saw for a field."""

    FOUND = "found"
    MISSING = "missing"
    UNREADABLE = "unreadable"


class Confidence(str, Enum):
    """How much we trust a field. Set by code, never by the model."""

    HIGH = "high"
    LOW = "low"


class Status(str, Enum):
    """The decision for the whole document."""

    APPROVED = "approved"
    NEEDS_REVIEW = "needs_review"


class Strict(BaseModel):
    """Base class: unknown keys are an error, not silently ignored."""

    model_config = ConfigDict(extra="forbid")


class Field(Strict, Generic[T]):
    """One piece of information on the invoice.

    `T` is the type of the clean value: str, date or Decimal.
    """

    raw: str | None = SchemaInfo(
        description="The text exactly as printed on the invoice, or null if there is none.",
    )
    state: State = SchemaInfo(
        description=(
            "found: the text is on the invoice and you read it. "
            "missing: it is not on the invoice. "
            "unreadable: it is on the invoice but cannot be read."
        ),
    )
    value: SkipJsonSchema[T | None] = None
    confidence: SkipJsonSchema[Confidence | None] = None


class Tax(Strict):
    """One tax row, e.g. 'Sales tax 8.25%  119.63'."""

    label: Field[str] = SchemaInfo(description="The name of the tax as printed, e.g. 'VAT' or 'Sales tax'.")
    rate: Field[Decimal] = SchemaInfo(
        description="The tax rate as printed, e.g. '8.25%'. Missing if no rate is printed.",
    )
    amount: Field[Decimal] = SchemaInfo(description="The tax amount as printed.")


class LineItem(Strict):
    """One row of the line-item table."""

    item_code: Field[str] = SchemaInfo(
        description="The item or product code of this row as printed, e.g. 'ST-240'. Missing if the row has none.",
    )
    description: Field[str] = SchemaInfo(description="What was sold, as printed, without the item code.")
    quantity: Field[Decimal] = SchemaInfo(description="How many units, as printed.")
    unit_price: Field[Decimal] = SchemaInfo(description="The price of one unit, as printed.")
    amount: Field[Decimal] = SchemaInfo(description="The total for this row, as printed.")


class Taxes(Strict):
    """All tax rows, with one state for the whole list."""

    state: State = SchemaInfo(description="found if the invoice shows any tax, otherwise missing or unreadable.")
    items: list[Tax] = SchemaInfo(description="One entry per tax row, in printed order. Empty if none.")


class LineItems(Strict):
    """All line-item rows, with one state for the whole table."""

    state: State = SchemaInfo(description="found if the invoice has a line-item table, otherwise missing or unreadable.")
    items: list[LineItem] = SchemaInfo(description="One entry per row, in printed order. Empty if none.")


class Issue(Strict):
    """One failed check, in plain English.

    `field` points at the field, e.g. 'total' or 'line_items[2].quantity' (rows count from 0).
    """

    field: str
    reason: str


class Meta(Strict):
    """Run information, for the evaluation."""

    models: list[str] = []
    latency_ms: int = 0
    cost_usd: Decimal = Decimal("0.00")


class Invoice(Strict):
    """The nine fields the brief asks for, plus the result filled in by code."""

    vendor_name: Field[str] = SchemaInfo(description="The name of the company that issued the invoice.")
    invoice_number: Field[str] = SchemaInfo(description="The invoice number or ID, exactly as printed.")
    invoice_date: Field[date] = SchemaInfo(description="The date the invoice was issued.")
    due_date: Field[date] = SchemaInfo(description="The date payment is due.")
    currency: Field[str] = SchemaInfo(
        description="The currency of the amounts: a code (e.g. 'EUR') or symbol (e.g. '€') as printed.",
    )
    subtotal: Field[Decimal] = SchemaInfo(description="The total before tax.")
    taxes: Taxes = SchemaInfo(description="The tax rows.")
    total: Field[Decimal] = SchemaInfo(description="The final amount to pay, including tax.")
    line_items: LineItems = SchemaInfo(description="The rows of the line-item table.")

    # Filled by code only; never shown to the model.
    status: SkipJsonSchema[Status] = Status.NEEDS_REVIEW
    reviewed: SkipJsonSchema[bool] = False
    issues: SkipJsonSchema[list[Issue]] = []
    meta: SkipJsonSchema[Meta] = Meta()

    def fields(self) -> Iterator[tuple[str, Field]]:
        """Every Field in the invoice with its path, e.g. ("taxes[0].amount", field).

        Header fields first, then each tax row, then each line-item row.
        """
        for name in ("vendor_name", "invoice_number", "invoice_date", "due_date", "currency", "subtotal", "total"):
            yield name, getattr(self, name)
        for index, tax in enumerate(self.taxes.items):
            for name in ("label", "rate", "amount"):
                yield f"taxes[{index}].{name}", getattr(tax, name)
        for index, item in enumerate(self.line_items.items):
            for name in ("item_code", "description", "quantity", "unit_price", "amount"):
                yield f"line_items[{index}].{name}", getattr(item, name)
