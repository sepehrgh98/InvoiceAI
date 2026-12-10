"""The ports: fixed interfaces the outside world plugs into.

Each port is a `Protocol`: any class with the right methods fits, with no
inheritance needed. Adapters implement Loader, Reader and Writer; each check
in `core/checks/` implements Check.
"""

from pathlib import Path
from typing import Protocol

from invoiceai.models import Invoice, Issue


class ReaderError(Exception):
    """A Reader could not produce an invoice: API failure, timeout or a reply that
    does not match the schema. `raw_reply` keeps whatever the model sent, if anything.
    """

    def __init__(self, message: str, raw_reply: str | None = None):
        super().__init__(message)
        self.raw_reply = raw_reply


class Loader(Protocol):
    """Turns a file into page images."""

    def load(self, path: Path) -> list[bytes]:
        """Return one PNG image (as bytes) per page, in page order."""
        ...


class Reader(Protocol):
    """Reads page images and copies down what is printed."""

    model: str

    def read(self, pages: list[bytes]) -> Invoice:
        """Return the invoice as read: only `raw`, `state` and `meta` are filled.

        Raises ReaderError if no valid invoice could be read.
        """
        ...


# What one model produced for one file: (model name, its reading or its error).
ModelReading = tuple[str, Invoice | ReaderError]


class Writer(Protocol):
    """Saves a finished invoice, and each model's own reading, somewhere."""

    def write(self, invoice: Invoice, source: Path, readings: list[ModelReading]) -> Path:
        """Save the result for `source`, log `readings`, and return where the result was saved."""
        ...


class Check(Protocol):
    """One rule run on the agreed invoice."""

    name: str

    def run(self, invoice: Invoice) -> list[Issue]:
        """Return one Issue per problem found; an empty list means the check passed."""
        ...
