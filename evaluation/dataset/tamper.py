"""Broken copies of the golden invoices: one printed number replaced, so the invoice no longer adds up.

Tesseract finds where the number is printed; it is covered with a box in the
background colour and the new number is printed in its place. The copy's answer
key holds the number now printed: a faithful reading is right, and the checks
must send the invoice to review.

    python -m evaluation.dataset.tamper
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pytesseract
from PIL import Image, ImageDraw, ImageFont

from evaluation.answer_key import AnswerKey, load_key, save_key
from evaluation.dataset.degrade import GOLDEN, copy_name, page_image
from invoiceai.models import Status

Box = tuple[int, int, int, int]  # left, top, right, bottom, in pixels
PAD = 4  # pixels of margin around the covered number
# Arial matches the sample invoices and has the € sign; Pillow's built-in font is the fallback
# where Arial is not installed (it has no € and no bold, so check the copies by eye).
FONT, BOLD_FONT = "Arial.ttf", "Arial Bold.ttf"
ROW_PATH = re.compile(r"(\w+)\[(\d+)\]\.(\w+)")  # e.g. "line_items[1].amount"


@dataclass(frozen=True)
class Tamper:
    """One planted change: which number, what to print instead, and the new key value."""

    file: str  # the original invoice
    field: str  # its path in the answer key, e.g. "total" or "line_items[1].amount"
    printed: str  # the text on the page now, as Tesseract reads it
    replacement: str  # the text to print instead
    value: Decimal  # the replacement as a normalized key value
    bold: bool = False  # True when the original number is printed in bold


TAMPERS = [
    Tamper("01_maple_tech_invoice_sample.pdf", "total", "$2,816.89", "$2,861.89", Decimal("2861.89"), bold=True),
    Tamper("02_atlas_office_invoice_sample.png", "line_items[1].amount", "$420.00", "$480.00", Decimal("480.00")),
    Tamper("04_nordlicht_labs_invoice_sample.pdf", "taxes[0].amount", "€196.00", "€169.00", Decimal("169.00")),
]


def find_text(page: Image.Image, text: str) -> Box:
    """Where `text` is printed, as one word found by Tesseract. It must appear exactly once."""
    words = pytesseract.image_to_data(page, output_type=pytesseract.Output.DICT)
    boxes = [
        (words["left"][i], words["top"][i], words["left"][i] + words["width"][i], words["top"][i] + words["height"][i])
        for i, word in enumerate(words["text"])
        if word.strip() == text
    ]
    if len(boxes) != 1:
        raise ValueError(f"Expected '{text}' once on the page, found it {len(boxes)} times.")
    return boxes[0]


def plant(page: Image.Image, box: Box, text: str, bold: bool = False) -> Image.Image:
    """Cover `box` with the background colour and print `text` in its place: same height, right edge and top."""
    left, top, right, bottom = box
    result = page.copy()
    draw = ImageDraw.Draw(result)
    background = page.getpixel((max(left - PAD - 3, 0), top))  # just left of the number: white, or a shaded row
    draw.rectangle((left - PAD, top - PAD, right + PAD, bottom + PAD), fill=background)

    font = _font_for_height(draw, text, bottom - top, BOLD_FONT if bold else FONT)
    _, ink_top, ink_right, _ = draw.textbbox((0, 0), text, font=font)  # where the ink falls, from the origin
    draw.text((right - ink_right, top - ink_top), text, fill="black", font=font)
    return result


def set_value(key: AnswerKey, path: str, value: Decimal) -> AnswerKey:
    """A copy of `key` with one value changed: "total" or a row field like "taxes[0].amount"."""
    result = key.model_copy(deep=True)
    row = ROW_PATH.fullmatch(path)
    if row:
        list_name, index, field = row.groups()
        setattr(getattr(result, list_name)[int(index)], field, value)
    else:
        setattr(result, path, value)
    return result


def make_broken_copies(golden: Path = GOLDEN, find: Callable[[Image.Image, str], Box] = find_text) -> list[str]:
    """Write one broken copy per entry in TAMPERS, each with its answer key. Returns the new file names."""
    made = []
    for tamper in TAMPERS:
        key = load_key(golden / "keys" / f"{tamper.file}.json")
        page = page_image(golden / "files" / tamper.file)
        name = copy_name(tamper.file, "tampered", ".png")
        plant(page, find(page, tamper.printed), tamper.replacement, tamper.bold).save(golden / "files" / name, format="PNG")
        broken = set_value(key, tamper.field, tamper.value).model_copy(
            update={
                "file": name,
                "expected_status": Status.NEEDS_REVIEW,
                "note": f"tampered: {tamper.field} changed from {tamper.printed} to {tamper.replacement}",
            }
        )
        save_key(broken, golden / "keys" / f"{name}.json")
        made.append(name)
    return made


def _font_for_height(draw: ImageDraw.ImageDraw, text: str, height: int, name: str) -> ImageFont.FreeTypeFont:
    """The font sized so `text` is drawn as tall as the number it replaces."""
    font = _load_font(name, height)
    _, top, _, bottom = draw.textbbox((0, 0), text, font=font)
    return _load_font(name, max(1, round(height * height / (bottom - top))))


def _load_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(name, size)
    except OSError:  # font not installed on this machine
        return ImageFont.load_default(size=size)


if __name__ == "__main__":
    for name in make_broken_copies():
        print(f"wrote {name}")
