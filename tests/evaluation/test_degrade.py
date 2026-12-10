"""Tests for evaluation/dataset/degrade.py, on small made-up pages. No API calls."""

import json

from PIL import Image, ImageDraw

from evaluation.answer_key import load_key
from evaluation.dataset.degrade import DAMAGES, blur, copy_name, make_damaged_copies, noise, shrink, tilt
from test_answer_key import KEY


def page(width: int = 400, height: int = 300) -> Image.Image:
    image = Image.new("RGB", (width, height), "white")
    ImageDraw.Draw(image).text((40, 40), "INVOICE AOS-77109  $1,569.63", fill="black")
    return image


def test_blur_changes_pixels_but_not_size():
    original = page()

    blurred = blur(original)

    assert blurred.size == original.size
    assert blurred.tobytes() != original.tobytes()


def test_tilt_makes_the_page_larger_with_white_corners():
    tilted = tilt(page())

    assert tilted.width > 400 and tilted.height > 300
    assert tilted.getpixel((0, 0)) == (255, 255, 255)


def test_noise_is_the_same_for_the_same_seed():
    assert noise(page(), seed=1).tobytes() == noise(page(), seed=1).tobytes()
    assert noise(page(), seed=1).tobytes() != noise(page(), seed=2).tobytes()


def test_noise_only_turns_pixels_black_or_white():
    colours = {colour for _, colour in noise(page()).getcolors(maxcolors=10_000)}

    assert (0, 0, 0) in colours
    assert colours <= {(0, 0, 0), (255, 255, 255)} | {colour for _, colour in page().getcolors(maxcolors=10_000)}


def test_shrink_halves_the_size():
    assert shrink(page(400, 300)).size == (200, 150)


def test_copy_name():
    assert copy_name("02_atlas.png", "blur", ".png") == "02_atlas__blur.png"
    assert copy_name("01_maple.pdf", "lowres", ".jpg") == "01_maple__lowres.jpg"


def test_make_damaged_copies_writes_files_and_keys(tmp_path):
    (tmp_path / "files").mkdir()
    (tmp_path / "keys").mkdir()
    page().save(tmp_path / "files" / "02_atlas_office_invoice_sample.png")
    (tmp_path / "keys" / "02_atlas_office_invoice_sample.png.json").write_text(json.dumps(KEY), encoding="utf-8")

    made = make_damaged_copies(tmp_path)

    assert len(made) == len(DAMAGES) == 4
    original = load_key(tmp_path / "keys" / "02_atlas_office_invoice_sample.png.json")
    for name in made:
        assert (tmp_path / "files" / name).is_file()
        copy = load_key(tmp_path / "keys" / f"{name}.json")
        assert copy.file == name
        assert copy.note.startswith("damage: ")
        assert copy.model_dump(exclude={"file", "note"}) == original.model_dump(exclude={"file", "note"})
    assert Image.open(tmp_path / "files" / "02_atlas_office_invoice_sample__lowres.jpg").format == "JPEG"


def test_running_twice_does_not_copy_the_copies(tmp_path):
    (tmp_path / "files").mkdir()
    (tmp_path / "keys").mkdir()
    page().save(tmp_path / "files" / "02_atlas_office_invoice_sample.png")
    (tmp_path / "keys" / "02_atlas_office_invoice_sample.png.json").write_text(json.dumps(KEY), encoding="utf-8")

    make_damaged_copies(tmp_path)
    make_damaged_copies(tmp_path)

    assert len(list((tmp_path / "keys").glob("*.json"))) == 1 + 4
