"""Tests for invoiceai/adapters/claude_reader.py, with a fake client. No API calls, no cost."""

import base64
from decimal import Decimal
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from replies import atlas_json

from invoiceai.adapters.claude_reader import ClaudeReader
from invoiceai.adapters.vlm import invoice_schema
from invoiceai.ports import ReaderError

PAGE = b"\x89PNG fake page"
REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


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


def test_request_shape():
    client = FakeClient(response(atlas_json()))

    ClaudeReader("claude-sonnet-5-5", client=client).read([PAGE, PAGE])

    request = client.request
    assert request["model"] == "claude-sonnet-5-5"
    assert "exactly as printed" in request["system"]
    assert request["output_config"] == {"effort": "low", "format": {"type": "json_schema", "schema": invoice_schema()}}
    assert "temperature" not in request
    images = [block for block in request["messages"][0]["content"] if block["type"] == "image"]
    assert len(images) == 2
    assert base64.b64decode(images[0]["source"]["data"]) == PAGE
    assert images[0]["source"]["media_type"] == "image/png"


def test_good_reply_gives_invoice_with_meta():
    reader = ClaudeReader("claude-sonnet-5-5", client=FakeClient(response(atlas_json())))

    invoice = reader.read([PAGE])

    assert invoice.invoice_number.raw == "AOS-77109"
    assert invoice.meta.models == ["claude-sonnet-5-5"]
    assert invoice.meta.cost_usd == Decimal("0.02")  # 5,000 x $2/M + 1,000 x $10/M
    assert invoice.meta.latency_ms >= 0


def test_haiku_price():
    reader = ClaudeReader("claude-haiku-5-5", client=FakeClient(response(atlas_json())))

    assert reader.read([PAGE]).meta.cost_usd == Decimal("0.001")  # 5,000 x $0.10/M + 1,000 x $0.50/M


def test_unknown_model_is_rejected():
    with pytest.raises(ValueError, match="No price known"):
        ClaudeReader("claude-unknown", client=FakeClient(None))


def test_refusal():
    reader = ClaudeReader("claude-sonnet-5-5", client=FakeClient(response("", stop_reason="refusal")))

    with pytest.raises(ReaderError, match="declined"):
        reader.read([PAGE])


def test_cut_off_reply_keeps_raw_text():
    reader = ClaudeReader("claude-sonnet-5-5", client=FakeClient(response('{"vendor', stop_reason="max_tokens")))

    with pytest.raises(ReaderError, match="cut off") as caught:
        reader.read([PAGE])

    assert caught.value.raw_reply == '{"vendor'


def test_broken_reply_keeps_raw_text():
    reader = ClaudeReader("claude-sonnet-5-5", client=FakeClient(response("not json")))

    with pytest.raises(ReaderError) as caught:
        reader.read([PAGE])

    assert caught.value.raw_reply == "not json"


def test_api_error_after_retries():
    error = anthropic.InternalServerError("Overloaded", response=httpx2.Response(529, request=REQUEST), body=None)
    reader = ClaudeReader("claude-sonnet-5-5", client=FakeClient(error))

    with pytest.raises(ReaderError, match="Claude API error 529: Overloaded"):
        reader.read([PAGE])


def test_timeout():
    reader = ClaudeReader("claude-sonnet-5-5", client=FakeClient(anthropic.APITimeoutError(request=REQUEST)))

    with pytest.raises(ReaderError, match="Could not reach the Claude API"):
        reader.read([PAGE])
