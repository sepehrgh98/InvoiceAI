"""Loaders: turn an invoice file into one PNG image per page.

Every input becomes images (decision 18): one code path, and the PDF text layer
is not used. Errors are not caught here; the pipeline sends a file that cannot
be loaded to review and goes on with the rest of the batch.
"""

from io import BytesIO
from pathlib import Path

import pypdfium2
from PIL import Image

from invoiceai.ports import Loader

DPI = 200
PDF_POINTS_PER_INCH = 72  # PDF page sizes are in points: 1/72 inch
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


class PdfLoader:
    """Renders each PDF page at 200 DPI."""

    def load(self, path: Path) -> list[bytes]:
        pdf = pypdfium2.PdfDocument(path)
        try:
            return [_to_png(page.render(scale=DPI / PDF_POINTS_PER_INCH).to_pil()) for page in pdf]
        finally:
            pdf.close()


class ImageLoader:
    """Opens one image file and re-saves it as PNG."""

    def load(self, path: Path) -> list[bytes]:
        with Image.open(path) as image:
            return [_to_png(image)]


def loader_for(path: Path) -> Loader:
    """Pick the loader from the file extension. Raises ValueError for any other type."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return PdfLoader()
    if suffix in IMAGE_SUFFIXES:
        return ImageLoader()
    raise ValueError(f"Unsupported file type '{suffix}': expected .pdf, .png, .jpg, .jpeg or .webp.")


def _to_png(image: Image.Image) -> bytes:
    """Encode as PNG. Transparent areas go on white, so they cannot turn black and hide text."""
    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        background = Image.new("RGB", image.size, "white")
        background.paste(image, mask=image.getchannel("A"))
        image = background
    elif image.mode != "RGB":
        image = image.convert("RGB")  # e.g. CMYK or greyscale scans
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
