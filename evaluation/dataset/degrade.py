"""Damaged copies of the golden invoices: blur, tilt, noise, and low resolution with JPEG artifacts.

Each damage keeps the invoice readable, so a damaged copy keeps its original's
answer key and is still expected to be approved. Copies are named
`<original>__<damage><suffix>`; files without "__" are the originals.

    python -m evaluation.dataset.degrade
"""

import io
import random
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageFilter

from evaluation.answer_key import load_key, save_key
from invoiceai.adapters.loaders import loader_for

GOLDEN = Path("datasets/golden")

# How strong each damage is: noticeable, but still readable by a person.
BLUR_RADIUS = 2  # pixels, on a 200 DPI page
TILT_DEGREES = 3
NOISE_SHARE = 0.05  # share of pixels turned black or white (salt and pepper)
NOISE_SEED = 7  # fixed, so every run gives the same file
LOWRES_SCALE = 0.5  # 200 DPI -> about 100 DPI
JPEG_QUALITY = 30  # low quality: visible JPEG artifacts


def blur(page: Image.Image) -> Image.Image:
    return page.filter(ImageFilter.GaussianBlur(BLUR_RADIUS))


def tilt(page: Image.Image) -> Image.Image:
    """Rotate the page; the corners that appear are filled white, like a scanner bed."""
    return page.rotate(TILT_DEGREES, resample=Image.Resampling.BICUBIC, expand=True, fillcolor="white")


def noise(page: Image.Image, seed: int = NOISE_SEED) -> Image.Image:
    """Salt-and-pepper speckle, like dust on a scanner: random pixels turned black or white.

    Sparse on purpose: speckle on every pixel makes a PNG of 5-12 MB, over the API's image limit.
    """
    rng = random.Random(seed)
    result = page.copy()
    pixels = result.load()
    for _ in range(round(page.width * page.height * NOISE_SHARE)):
        pixels[rng.randrange(page.width), rng.randrange(page.height)] = rng.choice([(0, 0, 0), (255, 255, 255)])
    return result


def shrink(page: Image.Image) -> Image.Image:
    """Half the resolution. The JPEG artifacts come from saving as .jpg (see save_image)."""
    size = (round(page.width * LOWRES_SCALE), round(page.height * LOWRES_SCALE))
    return page.resize(size, Image.Resampling.BILINEAR)


@dataclass(frozen=True)
class Damage:
    name: str
    apply: Callable[[Image.Image], Image.Image]
    suffix: str  # file type of the copy
    description: str  # written into the copy's answer key as its note


DAMAGES = [
    Damage("blur", blur, ".png", f"damage: blur (Gaussian, radius {BLUR_RADIUS} px)"),
    Damage("tilt", tilt, ".png", f"damage: tilt ({TILT_DEGREES} degrees)"),
    Damage("noise", noise, ".png", f"damage: noise (salt and pepper on {NOISE_SHARE:.0%} of pixels)"),
    Damage("lowres", shrink, ".jpg", f"damage: low resolution ({LOWRES_SCALE:.0%} size, JPEG quality {JPEG_QUALITY})"),
]


def page_image(path: Path) -> Image.Image:
    """The page as the pipeline sees it, through the same loader (PDF rendered at 200 DPI)."""
    pages = loader_for(path).load(path)
    if len(pages) != 1:
        raise ValueError(f"{path.name}: expected 1 page, found {len(pages)}. Only one-page invoices can be copied.")
    return Image.open(io.BytesIO(pages[0])).convert("RGB")


def save_image(image: Image.Image, path: Path) -> None:
    """Save as PNG, or as a low-quality JPEG when the name ends in .jpg."""
    if path.suffix == ".jpg":
        image.save(path, format="JPEG", quality=JPEG_QUALITY)
    else:
        image.save(path, format="PNG")


def copy_name(original: str, label: str, suffix: str) -> str:
    """`02_atlas.png`, "blur", ".png" -> `02_atlas__blur.png`."""
    return f"{Path(original).stem}__{label}{suffix}"


def original_keys(golden: Path) -> list[Path]:
    """The answer keys of the real samples, not of earlier copies."""
    return sorted(path for path in (golden / "keys").glob("*.json") if "__" not in path.name)


def make_damaged_copies(golden: Path = GOLDEN) -> list[str]:
    """Write every damage of every original, each with its answer key. Returns the new file names."""
    made = []
    for key_path in original_keys(golden):
        key = load_key(key_path)
        page = page_image(golden / "files" / key.file)
        for damage in DAMAGES:
            name = copy_name(key.file, damage.name, damage.suffix)
            save_image(damage.apply(page), golden / "files" / name)
            save_key(key.model_copy(update={"file": name, "note": damage.description}), golden / "keys" / f"{name}.json")
            made.append(name)
    return made


if __name__ == "__main__":
    for name in make_damaged_copies():
        print(f"wrote {name}")
