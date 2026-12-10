"""Tests for evaluation/dataset/tamper.py, with a fake text finder. No API calls."""

import json
import shutil
from decimal import Decimal

import pytest
from PIL import Image, ImageDraw, ImageFont

from evaluation.answer_key import AnswerKey, load_key
from evaluation.dataset.tamper import Tamper, find_text, make_broken_copies, plant, set_value
from invoiceai.models import Status
from test_answer_key import KEY

BOX = (200, 100, 300, 130)


def page() -> Image.Image:
    image = Image.new("RGB", (400, 300), "white")
    ImageDraw.Draw(image).rectangle(BOX, fill="black")  # stands in for the printed number
    return image


def test_plant_covers_the_old_number_and_prints_the_new_one():
    original = page()

    broken = plant(original, BOX, "$480.00")

    assert broken.getpixel((BOX[0] + 1, BOX[1] + 1)) == (255, 255, 255)  # the old ink is gone
    inside = broken.crop(BOX).getcolors(maxcolors=10_000)
    assert any(colour != (255, 255, 255) for _, colour in inside)  # new ink is there
    assert broken.crop((0, 0, 150, 300)).tobytes() == original.crop((0, 0, 150, 300)).tobytes()  # rest untouched


def test_plant_uses_the_background_colour_of_a_shaded_row():
    shaded = Image.new("RGB", (400, 300), (230, 240, 230))

    broken = plant(shaded, BOX, "1")

    assert broken.getpixel((BOX[0] - 2, BOX[1])) == (230, 240, 230)


def test_set_value_header_field():
    key = AnswerKey.model_validate(KEY)

    changed = set_value(key, "total", Decimal("1579.63"))

    assert changed.total == Decimal("1579.63")
    assert key.total == Decimal("1569.63")  # the original is not changed


def test_set_value_row_field():
    key = AnswerKey.model_validate(KEY)

    changed = set_value(key, "line_items[0].amount", Decimal("950.00"))

    assert changed.line_items[0].amount == Decimal("950.00")
    assert key.line_items[0].amount == Decimal("900.00")


def test_make_broken_copies_writes_file_and_key(tmp_path, monkeypatch):
    (tmp_path / "files").mkdir()
    (tmp_path / "keys").mkdir()
    page().save(tmp_path / "files" / "02_atlas_office_invoice_sample.png")
    (tmp_path / "keys" / "02_atlas_office_invoice_sample.png.json").write_text(json.dumps(KEY), encoding="utf-8")
    one = Tamper("02_atlas_office_invoice_sample.png", "total", "$1,569.63", "$1,579.63", Decimal("1579.63"))
    monkeypatch.setattr("evaluation.dataset.tamper.TAMPERS", [one])

    made = make_broken_copies(tmp_path, find=lambda image, text: BOX)

    assert made == ["02_atlas_office_invoice_sample__tampered.png"]
    assert (tmp_path / "files" / made[0]).is_file()
    key = load_key(tmp_path / "keys" / f"{made[0]}.json")
    assert key.file == made[0]
    assert key.expected_status is Status.NEEDS_REVIEW
    assert key.total == Decimal("1579.63")
    assert key.note == "tampered: total changed from $1,569.63 to $1,579.63"


def test_text_not_found_is_an_error(monkeypatch):
    monkeypatch.setattr(
        "evaluation.dataset.tamper.pytesseract.image_to_data",
        lambda image, output_type: {"text": ["Total", "$1,569.63"], "left": [0, 0], "top": [0, 0], "width": [1, 1], "height": [1, 1]},
    )

    with pytest.raises(ValueError, match="found it 0 times"):
        find_text(page(), "$9,999.99")


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract is not installed")
def test_real_tesseract_finds_a_printed_number():
    image = Image.new("RGB", (600, 150), "white")
    ImageDraw.Draw(image).text((300, 50), "$1,569.63", fill="black", font=ImageFont.load_default(size=40))

    left, top, right, bottom = find_text(image, "$1,569.63")

    assert 280 <= left <= 320 and 40 <= top <= 70 and right > left and bottom > top
