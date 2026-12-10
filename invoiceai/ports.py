"""The ports: fixed interfaces the outside world plugs into.

Each port is a `Protocol`: any class with the right methods fits, with no
inheritance needed. Adapters implement Loader, Reader and Writer; each check
in `core/checks/` implements Check.
"""

from pathlib import Path
from typing import Protocol

from invoiceai.models import Invoice, Issue, Reading


class Loader(Protocol):
    """Turns a file into page images."""

    def load(self, path: Path) -> list[bytes]:
        """Return one PNG image (as bytes) per page, in page order."""
        ...


class Reader(Protocol):
    """Reads page images and copies down what is printed."""

    model: str

    def read(self, pages: list[bytes]) -> Reading:
        """Return one Reading. Never raises: failures go in `Reading.error`."""
        ...


class Writer(Protocol):
    """Saves a finished invoice somewhere."""

    def write(self, invoice: Invoice, source: Path) -> Path:
        """Save the result for `source` and return where it was saved."""
        ...


class Check(Protocol):
    """One rule run on the agreed invoice."""

    name: str

    def run(self, invoice: Invoice) -> list[Issue]:
        """Return one Issue per problem found; an empty list means the check passed."""
        ...
