"""The pipeline: wires the ports and the core together.

    load pages -> reader and checker read in parallel -> normalize both -> compare
    -> checks -> decide -> write

Any failure goes to review, never silently to approved.

Single-reader mode (no checker in the config): one model reads, there is nothing
to compare, and only the checks can send the invoice to review. Used by the
one-model setups in the evaluation.
"""

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

from invoiceai.adapters.claude_reader import ClaudeReader
from invoiceai.adapters.json_writer import JsonFileWriter
from invoiceai.adapters.loaders import loader_for
from invoiceai.adapters.ocr_reader import OcrReader
from invoiceai.adapters.ollama_reader import OllamaReader
from invoiceai.core.checks import CHECKS
from invoiceai.core.compare import HEADER_FIELDS, compare
from invoiceai.core.decide import decide
from invoiceai.core.normalize import normalize_invoice
from invoiceai.models import Confidence, Invoice, Issue, Meta
from invoiceai.ports import Check, ModelReading, Reader, ReaderError, Writer

READERS = {"claude": ClaudeReader, "ollama": OllamaReader, "ocr": OcrReader}


def load_pages(path: Path) -> list[bytes]:
    """Pick the loader by file extension and load the page images."""
    return loader_for(path).load(path)


class Pipeline:
    """One file in, one saved result out."""

    def __init__(
        self,
        reader: Reader,
        checker: Reader | None,
        checks: list[Check],
        writer: Writer,
        load: Callable[[Path], list[bytes]] = load_pages,
    ):
        self.reader = reader
        self.checker = checker  # None means single-reader mode
        self.readers = [reader] if checker is None else [reader, checker]
        self.checks = checks
        self.writer = writer
        self.load = load

    def run(self, path: Path) -> tuple[Invoice, Path]:
        """Process one file. Returns the final invoice and where it was saved."""
        start = time.perf_counter()
        try:
            pages = self.load(path)
        except Exception as error:  # any file problem: review, and the batch goes on
            readings: list[ModelReading] = []
            result = _failed_invoice([Issue(field="file", reason=f"File could not be opened: {error}")])
        else:
            readings = self._read_all(pages)
            result = self._verify(readings)

        result.meta = Meta(
            models=[reader.model for reader in self.readers],
            latency_ms=round((time.perf_counter() - start) * 1000),
            cost_usd=sum((r.meta.cost_usd for _, r in readings if isinstance(r, Invoice)), Decimal("0.00")),
        )
        saved = self.writer.write(result, path, readings)
        return result, saved

    def _read_all(self, pages: list[bytes]) -> list[ModelReading]:
        """All readers read at the same time; a file takes as long as the slowest one."""
        with ThreadPoolExecutor(max_workers=len(self.readers)) as pool:
            futures = [pool.submit(_read, reader, pages) for reader in self.readers]
            return [(reader.model, future.result()) for reader, future in zip(self.readers, futures)]

    def _verify(self, readings: list[ModelReading]) -> Invoice:
        """Compare, check and decide.

        Two readers: both answers are compared; if one failed, nothing can be confirmed.
        One reader (single-reader mode): no comparison, only the checks decide.
        """
        answered = [(model, normalize_invoice(r)) for model, r in readings if isinstance(r, Invoice)]
        failures = [Issue(field="reader", reason=f"{model} failed: {r}") for model, r in readings if isinstance(r, ReaderError)]

        if len(answered) == 2:
            (first_name, first), (second_name, second) = answered
            merged, issues = compare(first, second, first_name, second_name)
            return decide(merged, issues + self._run_checks(merged))

        if len(answered) == 1 and len(self.readers) == 1:  # single-reader mode: only checks decide
            [(_, only)] = answered
            return decide(only, self._run_checks(only))

        if len(answered) == 1:  # one of two models failed: show its reading, but trust nothing
            [(_, only)] = answered
            result = decide(only, failures + self._run_checks(only))
            return _all_low(result)

        return _failed_invoice(failures)

    def _run_checks(self, invoice: Invoice) -> list[Issue]:
        return [issue for check in self.checks for issue in check.run(invoice)]


def build_pipeline(config: dict) -> Pipeline:
    """Assemble the pipeline from config.yaml: models, checks and output folder.

    No `checker` section means single-reader mode.
    """
    checks = []
    for name in config["checks"]:
        if name not in CHECKS:
            raise ValueError(f"Unknown check '{name}' in config. Known checks: {', '.join(CHECKS)}.")
        checks.append(CHECKS[name]())
    return Pipeline(
        reader=_build_reader(config["reader"]),
        checker=_build_reader(config["checker"]) if "checker" in config else None,
        checks=checks,
        writer=JsonFileWriter(Path(config["output_dir"])),
    )


def _build_reader(settings: dict) -> Reader:
    kind = settings["type"]
    if kind not in READERS:
        raise ValueError(f"Unknown reader type '{kind}' in config. Known types: {', '.join(READERS)}.")
    return READERS[kind](settings["model"])


def _read(reader: Reader, pages: list[bytes]) -> Invoice | ReaderError:
    """Run one reader; a failure becomes a ReaderError value instead of stopping the pipeline."""
    try:
        return reader.read(pages)
    except ReaderError as error:
        return error
    except Exception as error:  # a bug or surprise in an adapter must still end in review
        return ReaderError(f"Unexpected error: {error!r}")


def _failed_invoice(issues: list[Issue]) -> Invoice:
    """An invoice where nothing could be read: every field unreadable and low."""
    unreadable = {"raw": None, "state": "unreadable"}
    data = {name: unreadable for name in HEADER_FIELDS}
    data["taxes"] = {"state": "unreadable", "items": []}
    data["line_items"] = {"state": "unreadable", "items": []}
    return _all_low(decide(Invoice.model_validate(data), issues))


def _all_low(invoice: Invoice) -> Invoice:
    """Mark every field low: used when the readings could not be cross-checked."""
    for _, field in invoice.fields():
        field.confidence = Confidence.LOW
    return invoice
