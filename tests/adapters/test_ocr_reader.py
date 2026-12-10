"""Tests for invoiceai/adapters/ocr_reader.py, with a fake OCR function and a fake client. No API calls."""

import io
import shutil
from decimal import Decimal

import pytest
from PIL import Image, ImageDraw, ImageFont
from replies import FakeClient, atlas_json, response

from invoiceai.adapters.claude_reader import ClaudeReader
from invoiceai.adapters.ocr_reader import OcrReader, tesseract_ocr
from invoiceai.ports import ReaderError

SONNET = "claude-sonnet-5-5"


def fake_ocr(texts: list[str]):
    """An OCR function that returns the given texts, one per page, in order."""
    pages = iter(texts)
    return lambda png: next(pages)


def test_sends_text_and_no_images():
    client = FakeClient(response(atlas_json()))

    OcrReader(SONNET, client=client, ocr=fake_ocr(["INVOICE AOS-77109"])).read([b"page"])

    content = client.request["messages"][0]["content"]
    assert [block["type"] for block in content] == ["text"]
    assert "turned into text by OCR" in content[0]["text"]
    assert "INVOICE AOS-77109" in content[0]["text"]


def test_same_system_prompt_and_schema_as_the_image_reader():
    ocr_client, image_client = FakeClient(response(atlas_json())), FakeClient(response(atlas_json()))

    OcrReader(SONNET, client=ocr_client, ocr=fake_ocr(["text"])).read([b"page"])
    ClaudeReader(SONNET, client=image_client).read([b"page"])

    assert ocr_client.request["system"] == image_client.request["system"]
    assert ocr_client.request["output_config"] == image_client.request["output_config"]
    assert ocr_client.request["model"] == SONNET


def test_every_page_is_sent_in_order_with_markers():
    client = FakeClient(response(atlas_json()))

    OcrReader(SONNET, client=client, ocr=fake_ocr(["first page", "second page"])).read([b"p1", b"p2"])

    text = client.request["messages"][0]["content"][0]["text"]
    assert text.index("--- Page 1 ---\nfirst page") < text.index("--- Page 2 ---\nsecond page")


def test_good_reply_gives_invoice_with_cost():
    reader = OcrReader(SONNET, client=FakeClient(response(atlas_json())), ocr=fake_ocr(["text"]))

    invoice = reader.read([b"page"])

    assert invoice.invoice_number.raw == "AOS-77109"
    assert invoice.meta.models == [SONNET]
    assert invoice.meta.cost_usd == Decimal("0.02")  # 5,000 x $2/M + 1,000 x $10/M


def test_no_text_found_fails_without_calling_the_model():
    client = FakeClient(response(atlas_json()))

    with pytest.raises(ReaderError, match="OCR found no text"):
        OcrReader(SONNET, client=client, ocr=fake_ocr(["  \n", ""])).read([b"p1", b"p2"])

    assert client.request is None


def test_ocr_crash_becomes_a_reader_error():
    def broken_ocr(png: bytes) -> str:
        raise RuntimeError("tesseract is not installed")

    with pytest.raises(ReaderError, match="OCR failed: tesseract is not installed"):
        OcrReader(SONNET, client=FakeClient(None), ocr=broken_ocr).read([b"page"])


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract is not installed")
def test_real_tesseract_reads_printed_text():
    image = Image.new("RGB", (600, 120), "white")
    ImageDraw.Draw(image).text((20, 30), "INVOICE AOS-77109", fill="black", font=ImageFont.load_default(size=40))
    png = io.BytesIO()
    image.save(png, format="PNG")

    assert "AOS-77109" in tesseract_ocr(png.getvalue())
