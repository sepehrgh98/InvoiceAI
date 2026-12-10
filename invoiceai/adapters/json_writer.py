"""JsonFileWriter: saves each result as a JSON file and logs every model reading.

outputs/approved/<file>.json       approved invoices
outputs/needs_review/<file>.json   the finance team's work queue
outputs/readings.jsonl             one line per model reading (or error), appended on every run
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from invoiceai.models import Invoice, Status
from invoiceai.ports import ModelReading

FOLDERS = {Status.APPROVED: "approved", Status.NEEDS_REVIEW: "needs_review"}
READINGS_LOG = "readings.jsonl"


class JsonFileWriter:
    """A Writer that uses plain files, so results can be read and reviewed without any tool."""

    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)

    def write(self, invoice: Invoice, source: Path, readings: list[ModelReading]) -> Path:
        # The full file name, e.g. "a.pdf.json", so "a.pdf" and "a.png" never overwrite each other.
        name = f"{source.name}.json"
        target = self.output_dir / FOLDERS[invoice.status] / name
        for folder in FOLDERS.values():  # a rerun may move a result: never keep it in both folders
            old = self.output_dir / folder / name
            if old != target:
                old.unlink(missing_ok=True)

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(invoice.model_dump_json(indent=2) + "\n", encoding="utf-8")
        self._log_readings(source, readings)
        return target

    def _log_readings(self, source: Path, readings: list[ModelReading]) -> None:
        """Append one line per model: its reading, or its error and raw reply."""
        time = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        with open(self.output_dir / READINGS_LOG, "a", encoding="utf-8") as log:
            for model, reading in readings:
                entry = {"time": time, "file": source.name, "model": model}
                if isinstance(reading, Invoice):
                    entry["reading"] = reading.model_dump(mode="json")
                else:
                    entry["error"] = str(reading)
                    entry["raw_reply"] = reading.raw_reply
                log.write(json.dumps(entry, ensure_ascii=False) + "\n")
