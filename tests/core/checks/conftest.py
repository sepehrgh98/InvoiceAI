"""The 3 samples as merged, normalized invoices, shared by the check tests.

Each fixture builds a fresh invoice, so a test can change it freely.
"""

import pytest

from invoiceai.core.normalize import normalize_invoice
from invoiceai.models import Invoice


def found(raw: str) -> dict:
    return {"raw": raw, "state": "found"}


def missing() -> dict:
    return {"raw": None, "state": "missing"}


def line(description: str, quantity: str, unit_price: str, amount: str, item_code: str | None = None) -> dict:
    return {
        "item_code": found(item_code) if item_code else {"raw": None, "state": "missing"},
        "description": found(description),
        "quantity": found(quantity),
        "unit_price": found(unit_price),
        "amount": found(amount),
    }


def tax(label: str, rate: str, amount: str) -> dict:
    return {"label": found(label), "rate": found(rate), "amount": found(amount)}


def build(data: dict) -> Invoice:
    return normalize_invoice(Invoice.model_validate(data))


@pytest.fixture
def maple() -> Invoice:
    return build(
        {
            "vendor_name": found("MAPLE TECH SOLUTIONS INC."),
            "invoice_number": found("INV-2026-0842"),
            "invoice_date": found("2026-07-15"),
            "due_date": found("2026-08-14"),
            "currency": found("CAD"),
            "subtotal": found("$2,450.00"),
            "taxes": {"state": "found", "items": [tax("GST", "5%", "$122.50"), tax("QST", "9.975%", "$244.39")]},
            "total": found("$2,816.89"),
            "line_items": {
                "state": "found",
                "items": [
                    line("AI workstation setup and configuration", "1", "$1,650.00", "$1,650.00"),
                    line("Secure data migration service", "4 hrs", "$150.00", "$600.00"),
                    line("Priority support package", "1", "$200.00", "$200.00"),
                ],
            },
        }
    )


@pytest.fixture
def atlas() -> Invoice:
    return build(
        {
            "vendor_name": found("Atlas Office Supply Co."),
            "invoice_number": found("AOS-77109"),
            "invoice_date": found("2026-07-22"),
            "due_date": missing(),
            "currency": found("USD"),
            "subtotal": found("$1,450.00"),
            "taxes": {"state": "found", "items": [tax("Sales tax", "8.25%", "$119.63")]},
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
    )


@pytest.fixture
def nordlicht() -> Invoice:
    return build(
        {
            "vendor_name": found("Nordlicht Labs GmbH"),
            "invoice_number": found("NL-40851"),
            "invoice_date": found("2026-07-30"),
            "due_date": missing(),
            "currency": found("EUR"),
            "subtotal": found("€980.00"),
            "taxes": {"state": "found", "items": [tax("VAT", "20%", "€196.00")]},
            "total": found("€1,176.00"),
            "line_items": {"state": "missing", "items": []},
        }
    )


@pytest.fixture
def samples(maple, atlas, nordlicht) -> list[Invoice]:
    return [maple, atlas, nordlicht]
