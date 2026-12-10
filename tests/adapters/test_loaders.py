"""Tests for invoiceai/adapters/loaders.py, on the real samples. No API calls."""

from io import BytesIO
from pathlib import Path

import pypdfium2
import pytest
from PIL import Image

from invoiceai.adapters.loaders import ImageLoader, PdfLoader, loader_for

SAMPLES = Path(__file__).parents[2] / "samples"
MAPLE = SAMPLES / "01_maple_tech_invoice_sample.pdf"
ATLAS = SAMPLES / "02_atlas_office_invoice_sample.png"
NORDLICHT = SAMPLES / "04_nordlicht_labs_invoice_sample.pdf"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def open_png(data: bytes) -> Image.Image:
    assert data.startswith(PNG_SIGNATURE)
    return Image.open(BytesIO(data))


@pytest.mark.parametrize("path", [MAPLE, ATLAS, NORDLICHT])
def test_each_sample_loads_as_one_png_page(path):
    pages = loader_for(path).load(path)

    assert len(pages) == 1
    assert open_png(pages[0]).mode == "RGB"


def test_pdf_is_rendered_at_200_dpi():
    # Maple is US Letter: 8.5 x 11 inches -> 1700 x 2200 pixels at 200 DPI.
    (page,) = PdfLoader().load(MAPLE)

    assert open_png(page).size == (1700, 2200)


def test_image_keeps_its_size():
    (page,) = ImageLoader().load(ATLAS)

    assert open_png(page).size == (2480, 3507)


def test_jpeg_becomes_png(tmp_path):
    path = tmp_path / "scan.jpg"
    Image.new("RGB", (40, 30), "white").save(path)

    (page,) = ImageLoader().load(path)

    assert open_png(page).size == (40, 30)


def test_transparent_background_becomes_white(tmp_path):
    path = tmp_path / "clear.png"
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(path)  # fully transparent black

    (page,) = ImageLoader().load(path)

    assert open_png(page).getpixel((5, 5)) == (255, 255, 255)


def test_greyscale_becomes_rgb(tmp_path):
    path = tmp_path / "grey.png"
    Image.new("L", (10, 10), 128).save(path)

    (page,) = ImageLoader().load(path)

    assert open_png(page).getpixel((5, 5)) == (128, 128, 128)


def test_multi_page_pdf_gives_one_image_per_page(tmp_path):
    path = tmp_path / "two_pages.pdf"
    first, second = Image.new("RGB", (100, 100), "white"), Image.new("RGB", (100, 100), "white")
    first.save(path, save_all=True, append_images=[second])

    assert len(PdfLoader().load(path)) == 2


@pytest.mark.parametrize(
    "name, loader",
    [("a.pdf", PdfLoader), ("a.PDF", PdfLoader), ("a.png", ImageLoader), ("a.JPG", ImageLoader),
     ("a.jpeg", ImageLoader), ("a.webp", ImageLoader)],
)
def test_loader_for_picks_by_extension(name, loader):
    assert isinstance(loader_for(Path(name)), loader)


def test_loader_for_rejects_other_types():
    with pytest.raises(ValueError, match="Unsupported file type '.docx'"):
        loader_for(Path("invoice.docx"))


def test_broken_pdf_raises(tmp_path):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"this is not a pdf")

    with pytest.raises(pypdfium2.PdfiumError, match="Failed to load document"):
        PdfLoader().load(path)
