"""Fakes for testing the pipeline without any API call."""

import copy
from decimal import Decimal
from pathlib import Path

from invoiceai.models import Invoice, Meta
from invoiceai.ports import ModelReading, ReaderError


def found(raw: str) -> dict:
    return {"raw": raw, "state": "found"}


def line(description: str, quantity: str, unit_price: str, amount: str, item_code: str | None = None) -> dict:
    return {
        "item_code": found(item_code) if item_code else {"raw": None, "state": "missing"},
        "description": found(description),
        "quantity": found(quantity),
        "unit_price": found(unit_price),
        "amount": found(amount),
    }


ATLAS = {
    "vendor_name": found("Atlas Office Supply Co."),
    "invoice_number": found("AOS-77109"),
    "invoice_date": found("2026-07-22"),
    "due_date": {"raw": None, "state": "missing"},
    "currency": found("USD"),
    "subtotal": found("$1,450.00"),
    "taxes": {
        "state": "found",
        "items": [{"label": found("Sales tax"), "rate": found("8.25%"), "amount": found("$119.63")}],
    },
    "total": found("$1,569.63"),
    "line_items": {
        "state": "found",
        "items": [
            line("Ergonomic task chair", "5", "$180.00", "$900.00", "ST-240"),
            line("Height-adjustable desk stand", "2", "$210.00", "$420.00", "DS-118"),
            line("USB-C cable bundle", "5", "$26.00", "$130.00", "CB-025"),
        ],
    },
}


def atlas_reply(**changes) -> dict:
    """Atlas as a model returns it (raw and state only). `changes` replace top-level keys."""
    reply = copy.deepcopy(ATLAS)
    reply.update(changes)
    return reply


class FakeReader:
    """A Reader that returns a prepared reply, or raises a prepared error."""

    def __init__(self, model: str, reply: dict | Exception, cost: str = "0.01", before_read=None):
        self.model = model
        self.reply = reply
        self.cost = Decimal(cost)
        self.before_read = before_read  # optional hook, e.g. to prove both readers run at once
        self.calls = 0

    def read(self, pages: list[bytes]) -> Invoice:
        self.calls += 1
        if self.before_read:
            self.before_read()
        if isinstance(self.reply, Exception):
            raise self.reply
        invoice = Invoice.model_validate(self.reply)
        invoice.meta = Meta(models=[self.model], latency_ms=10, cost_usd=self.cost)
        return invoice


class FakeWriter:
    """A Writer that keeps what it was given in memory."""

    def __init__(self):
        self.saved: list[tuple[Invoice, Path, list[ModelReading]]] = []

    def write(self, invoice: Invoice, source: Path, readings: list[ModelReading]) -> Path:
        self.saved.append((invoice, source, readings))
        return Path("memory") / invoice.status.value / f"{source.name}.json"


def fake_load(path: Path) -> list[bytes]:
    return [b"page"]


def failing_load(path: Path) -> list[bytes]:
    raise ValueError(f"Unsupported file type '{path.suffix}'")


__all__ = ["FakeReader", "FakeWriter", "ReaderError", "atlas_reply", "fake_load", "failing_load", "found"]
