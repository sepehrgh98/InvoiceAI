"""Shared by the reader tests: Atlas as JSON text the way a model sends it, and a fake Claude client."""

import json
from types import SimpleNamespace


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


def response(text: str, stop_reason: str = "end_turn", input_tokens: int = 5000, output_tokens: int = 1000):
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=text)],
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens),
    )


class FakeClient:
    """Stands in for anthropic.Anthropic: records the request, returns or raises what it is given."""

    def __init__(self, result):
        self.result = result
        self.request = None
        self.messages = self

    def create(self, **request):
        self.request = request
        if isinstance(self.result, Exception):
            raise self.result
        return self.result
