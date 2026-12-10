"""OllamaReader: reads an invoice with a local vision model served by Ollama.

Only the Ollama call lives here; the prompt, schema and reply parsing are shared
(adapters/vlm.py). The model runs on this machine, so the cost is zero and there
are no network retries. Ollama's `format` option restricts the reply to the schema.
"""

import time
from decimal import Decimal

import httpx
import ollama

from invoiceai.adapters.vlm import USER_MESSAGE, build_prompt, invoice_schema, parse_reply
from invoiceai.models import Invoice, Meta
from invoiceai.ports import ReaderError

DEFAULT_HOST = "http://localhost:11434"
TIMEOUT_SECONDS = 300  # local models on a laptop can be slow
CONTEXT_TOKENS = 16384  # Ollama's default (4096) is too small for the prompt, schema and page images


class OllamaReader:
    """A Reader backed by one local Ollama model, e.g. 'qwen2.5vl:7b'."""

    def __init__(self, model: str, client: ollama.Client | None = None, host: str = DEFAULT_HOST):
        self.model = model
        self.client = client or ollama.Client(host=host, timeout=TIMEOUT_SECONDS)
        self.prompt = build_prompt()
        self.schema = invoice_schema()

    def read(self, pages: list[bytes]) -> Invoice:
        start = time.perf_counter()
        try:
            response = self.client.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.prompt},
                    {"role": "user", "content": USER_MESSAGE, "images": pages},
                ],
                format=self.schema,
                options={"temperature": 0, "num_ctx": CONTEXT_TOKENS},
            )
        except ollama.ResponseError as error:
            raise ReaderError(f"Ollama error {error.status_code}: {error.error}") from error
        except ConnectionError as error:  # Ollama is not running
            raise ReaderError(f"Could not reach Ollama: {error}") from error
        except httpx.TimeoutException as error:
            raise ReaderError(f"Ollama did not answer within {TIMEOUT_SECONDS} seconds.") from error
        latency_ms = round((time.perf_counter() - start) * 1000)

        text = response.message.content or ""
        if response.done_reason == "length":
            raise ReaderError("Reply was cut off at the token limit.", raw_reply=text)

        invoice = parse_reply(text)
        invoice.meta = Meta(models=[self.model], latency_ms=latency_ms, cost_usd=Decimal("0.00"))
        return invoice
