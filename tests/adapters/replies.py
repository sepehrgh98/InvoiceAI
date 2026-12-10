"""A model reply for the reader tests: Atlas as JSON text, the way a model sends it."""

import json


def found(raw: str) -> dict:
    return {"raw": raw, "state": "found"}


def atlas_reply(**changes) -> dict:
    data = {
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
        "line_items": {"state": "missing", "items": []},
    }
    data.update(changes)
    return data


def atlas_json(**changes) -> str:
    return json.dumps(atlas_reply(**changes))
