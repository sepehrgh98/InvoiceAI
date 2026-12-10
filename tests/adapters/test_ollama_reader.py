"""Tests for invoiceai/adapters/ollama_reader.py, with a fake client. Ollama need not be running."""

from decimal import Decimal
from types import SimpleNamespace

import httpx
import ollama
import pytest
from replies import atlas_json

from invoiceai.adapters.ollama_reader import OllamaReader
from invoiceai.adapters.vlm import invoice_schema
from invoiceai.ports import ReaderError

PAGE = b"\x89PNG fake page"
MODEL = "qwen2.5vl:7b"


def response(text: str, done_reason: str = "stop"):
    return SimpleNamespace(message=SimpleNamespace(content=text), done_reason=done_reason)


class FakeClient:
    """Stands in for ollama.Client: records the request, returns or raises what it is given."""

    def __init__(self, result):
        self.result = result
        self.request = None

    def chat(self, **request):
        self.request = request
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_request_shape():
    client = FakeClient(response(atlas_json()))

    OllamaReader(MODEL, client=client).read([PAGE, PAGE])

    request = client.request
    assert request["model"] == MODEL
    assert request["format"] == invoice_schema()
    assert request["options"] == {"temperature": 0, "num_ctx": 16384}
    system, user = request["messages"]
    assert "exactly as printed" in system["content"]
    assert user["images"] == [PAGE, PAGE]


def test_same_prompt_as_every_other_reader():
    from invoiceai.adapters.vlm import build_prompt

    assert OllamaReader(MODEL, client=FakeClient(None)).prompt == build_prompt()


def test_good_reply_gives_invoice_with_zero_cost():
    invoice = OllamaReader(MODEL, client=FakeClient(response(atlas_json()))).read([PAGE])

    assert invoice.vendor_name.raw == "Atlas Office Supply Co."
    assert invoice.meta.models == [MODEL]
    assert invoice.meta.cost_usd == Decimal("0.00")


def test_cut_off_reply():
    reader = OllamaReader(MODEL, client=FakeClient(response('{"vendor', done_reason="length")))

    with pytest.raises(ReaderError, match="cut off") as caught:
        reader.read([PAGE])

    assert caught.value.raw_reply == '{"vendor'


def test_broken_reply_keeps_raw_text():
    reader = OllamaReader(MODEL, client=FakeClient(response("not json")))

    with pytest.raises(ReaderError) as caught:
        reader.read([PAGE])

    assert caught.value.raw_reply == "not json"


def test_model_not_pulled():
    error = ollama.ResponseError('{"error": "model \'qwen2.5vl:7b\' not found"}', status_code=404)
    reader = OllamaReader(MODEL, client=FakeClient(error))

    with pytest.raises(ReaderError, match="Ollama error 404: model 'qwen2.5vl:7b' not found"):
        reader.read([PAGE])


def test_ollama_not_running():
    reader = OllamaReader(MODEL, client=FakeClient(ConnectionError("Failed to connect to Ollama.")))

    with pytest.raises(ReaderError, match="Could not reach Ollama"):
        reader.read([PAGE])


def test_timeout():
    reader = OllamaReader(MODEL, client=FakeClient(httpx.ReadTimeout("timed out")))

    with pytest.raises(ReaderError, match="did not answer within"):
        reader.read([PAGE])
