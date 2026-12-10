"""OcrReader: Tesseract turns the page images into text, then Claude reads the text.

Used by the "OCR + text LLM" evaluation setup, to test whether the model needs
to see the image. Same system prompt, schema, parsing and cost as ClaudeReader:
only the content of the user message changes (text instead of images).
"""

import io
import time
from collections.abc import Callable

import anthropic
import pytesseract
from PIL import Image

from invoiceai.adapters.claude_reader import ClaudeReader
from invoiceai.models import Invoice
from invoiceai.ports import ReaderError

# The shared prompt says "page images": this note tells the model what it gets instead.
OCR_MESSAGE = (
    "The page images of this invoice were turned into text by OCR. "
    "Read this text and fill in the answer form.\n\n{text}"
)


def tesseract_ocr(png: bytes) -> str:
    """Run Tesseract with its default settings (English, automatic page layout) on one page."""
    return pytesseract.image_to_string(Image.open(io.BytesIO(png)))


class OcrReader(ClaudeReader):
    """A Reader that sends OCR text, not images, to a Claude model."""

    def __init__(
        self,
        model: str,
        client: anthropic.Anthropic | None = None,
        ocr: Callable[[bytes], str] = tesseract_ocr,
    ):
        super().__init__(model, client)
        self.ocr = ocr  # replaceable, so tests need neither Tesseract nor the API

    def read(self, pages: list[bytes]) -> Invoice:
        start = time.perf_counter()  # latency includes the OCR time
        text = self._ocr_pages(pages)
        return self._ask([{"type": "text", "text": OCR_MESSAGE.format(text=text)}], start)

    def _ocr_pages(self, pages: list[bytes]) -> str:
        """OCR every page and join them with page markers. No text at all is an error."""
        try:
            texts = [self.ocr(page).strip() for page in pages]
        except Exception as error:  # Tesseract missing or crashed: this reading fails, the batch goes on
            raise ReaderError(f"OCR failed: {error}") from error
        if not any(texts):
            raise ReaderError("OCR found no text on any page.")
        return "\n\n".join(f"--- Page {number} ---\n{text}" for number, text in enumerate(texts, 1))
