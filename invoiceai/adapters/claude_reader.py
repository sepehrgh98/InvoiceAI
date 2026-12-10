"""ClaudeReader: reads an invoice with a Claude model through the Anthropic API.

Only the Claude call lives here; the prompt, schema and reply parsing are shared
(adapters/vlm.py). Temperature is not set: Claude Sonnet 5.5 and Haiku 5.5 reject
any non-default value. Structured outputs force the reply to match the schema.
"""

import base64
import time
from decimal import Decimal

import anthropic

from invoiceai.adapters.vlm import USER_MESSAGE, build_prompt, cost, invoice_schema, parse_reply
from invoiceai.models import Invoice, Meta
from invoiceai.ports import ReaderError

# USD per million tokens: (input, output). Haiku 5.5's price holds for prompts up to 100K tokens.
PRICES = {
    "claude-opus-5-5": (Decimal("4.00"), Decimal("20.00")),
    "claude-sonnet-5-5": (Decimal("2.00"), Decimal("10.00")),
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
}
MAX_TOKENS = 16000
MAX_RETRIES = 3  # network retries, done by the SDK; not a request to fix the answer
TIMEOUT_SECONDS = 120  # per attempt
EFFORT = "low"  # copying needs little thinking; thinking tokens are billed


class ClaudeReader:
    """A Reader backed by one Claude model."""

    def __init__(self, model: str, client: anthropic.Anthropic | None = None):
        if model not in PRICES:
            raise ValueError(f"No price known for '{model}': add it to PRICES in claude_reader.py.")
        self.model = model
        self.client = client or anthropic.Anthropic(max_retries=MAX_RETRIES, timeout=TIMEOUT_SECONDS)
        self.prompt = build_prompt()
        self.schema = invoice_schema()

    def read(self, pages: list[bytes]) -> Invoice:
        start = time.perf_counter()
        return self._ask([*map(_image_block, pages), {"type": "text", "text": USER_MESSAGE}], start)

    def _ask(self, content: list[dict], start: float) -> Invoice:
        """Send one user message to Claude and turn the reply into an Invoice.

        Shared with OcrReader, which sends text instead of images. `start` is when
        reading began, so the latency includes any work done before the call.
        """
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=self.prompt,
                messages=[{"role": "user", "content": content}],
                output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": self.schema}},
            )
        except anthropic.APIStatusError as error:
            raise ReaderError(f"Claude API error {error.status_code}: {error.message}") from error
        except anthropic.APIConnectionError as error:  # also covers timeouts
            raise ReaderError(f"Could not reach the Claude API: {error}") from error
        latency_ms = round((time.perf_counter() - start) * 1000)

        text = "".join(block.text for block in response.content if block.type == "text")
        if response.stop_reason == "refusal":
            raise ReaderError("Claude declined to read this invoice.", raw_reply=text or None)
        if response.stop_reason == "max_tokens":
            raise ReaderError("Reply was cut off at the token limit.", raw_reply=text)

        invoice = parse_reply(text)
        input_price, output_price = PRICES[self.model]
        invoice.meta = Meta(
            models=[self.model],
            latency_ms=latency_ms,
            cost_usd=cost(response.usage.input_tokens, response.usage.output_tokens, input_price, output_price),
        )
        return invoice


def _image_block(png: bytes) -> dict:
    """One page as a base64 image block."""
    data = base64.standard_b64encode(png).decode("ascii")
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}}
