"""The ablation: what one model alone would have given, from the reference run's own readings.

Each model's logged reading is replayed through the real pipeline in single-reader
mode (normalize -> checks -> decide, no comparison). No API call is made, and the
readings are exactly the ones the reference used, so the only difference between
"reference" and "one model alone" is the second model.
"""

import json
from pathlib import Path

from invoiceai.models import Invoice
from invoiceai.ports import Check, ModelReading, ReaderError
from invoiceai.pipeline import Pipeline


class ReplayReader:
    """A Reader that returns a logged reading (or raises its logged error) instead of calling a model."""

    def __init__(self, model: str, reading: Invoice | ReaderError):
        self.model = model
        self.reading = reading

    def read(self, pages: list[bytes]) -> Invoice:
        if isinstance(self.reading, ReaderError):
            raise self.reading
        return self.reading.model_copy(deep=True)


class NoWriter:
    """A Writer that keeps nothing: a replay must not touch the saved outputs."""

    def write(self, invoice: Invoice, source: Path, readings: list[ModelReading]) -> Path:
        return Path("replay")


def replay(model: str, reading: Invoice | ReaderError, checks: list[Check]) -> Invoice:
    """The final result single-reader mode gives for this reading."""
    pipeline = Pipeline(reader=ReplayReader(model, reading), checker=None, checks=checks, writer=NoWriter(), load=lambda path: [b""])
    result, _ = pipeline.run(Path("replay"))
    return result


def load_readings(path: Path) -> dict[str, dict[str, Invoice | ReaderError]]:
    """readings.jsonl as {file name: {model: reading or error}}."""
    readings: dict[str, dict[str, Invoice | ReaderError]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if "reading" in entry:
            reading: Invoice | ReaderError = Invoice.model_validate(entry["reading"])
        else:
            reading = ReaderError(entry["error"], raw_reply=entry.get("raw_reply"))
        readings.setdefault(entry["file"], {})[entry["model"]] = reading
    return readings
