"""Shared by every vision-model reader, whatever the provider.

The prompt, the schema, turning a reply into an Invoice, and cost. A reader
adapter (Claude, Ollama, ...) only has to make the call itself.
"""

import json
from decimal import Decimal
from pathlib import Path

from pydantic import ValidationError

from invoiceai.models import Invoice
from invoiceai.ports import ReaderError

PROMPT_FILE = Path(__file__).parent.parent / "prompts" / "extract.md"
USER_MESSAGE = "Read this invoice and fill in the answer form."
CODE_ONLY_KEYS = {"status", "reviewed", "issues", "meta"}
MILLION = Decimal(1_000_000)


def invoice_schema() -> dict:
    """The JSON schema the model must follow: only `raw` and `state` per field."""
    return Invoice.model_json_schema()


def build_prompt() -> str:
    """The same instructions for every model: extract.md plus the schema written out.

    The schema is in the text because some providers (e.g. Ollama) only use it to
    restrict the output; the model itself would never read the field descriptions.
    """
    schema = json.dumps(invoice_schema(), indent=2, ensure_ascii=False)
    return (
        PROMPT_FILE.read_text(encoding="utf-8")
        + "\n## Answer form\n\nReply with one JSON object that follows this schema:\n\n"
        + f"```json\n{schema}\n```\n"
    )


def parse_reply(text: str) -> Invoice:
    """Turn the model's reply into an Invoice. Raises ReaderError if it does not fit the schema."""
    try:
        invoice = Invoice.model_validate_json(text)
    except ValidationError as error:
        raise ReaderError(f"Reply does not match the schema ({error.error_count()} errors).", raw_reply=text) from error
    if _has_code_only_keys(invoice):
        raise ReaderError("Reply fills keys that only code may fill.", raw_reply=text)
    return invoice


def cost(input_tokens: int, output_tokens: int, input_price: Decimal, output_price: Decimal) -> Decimal:
    """Cost in USD. Prices are per million tokens."""
    return (input_tokens * input_price + output_tokens * output_price) / MILLION


def _has_code_only_keys(invoice: Invoice) -> bool:
    """True if the model sent `value`, `confidence`, `status`, ... which only our code fills."""
    if invoice.model_fields_set & CODE_ONLY_KEYS:
        return True
    return any(field.value is not None or field.confidence is not None for _, field in invoice.fields())
