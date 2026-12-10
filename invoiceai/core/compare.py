"""Compare two normalized readings of the same invoice, field by field.

Pure function: no files, no API calls. Code never picks a winner: when the two
readings disagree, the merged value is emptied (None) and an issue shows both
readings, so a person can decide.
"""

from invoiceai.core.normalize import text_key
from invoiceai.models import Field, Invoice, Issue, LineItems, State, Taxes

HEADER_FIELDS = (
    "vendor_name",
    "invoice_number",
    "invoice_date",
    "due_date",
    "currency",
    "subtotal",
    "total",
)
TAX_FIELDS = ("label", "rate", "amount")
LINE_ITEM_FIELDS = ("item_code", "description", "quantity", "unit_price", "amount")


def compare(first: Invoice, second: Invoice, first_name: str, second_name: str) -> tuple[Invoice, list[Issue]]:
    """Return the merged invoice and one issue per disagreement.

    `first` is the main reader: when both agree, the merged invoice keeps its text.
    Neither input is changed.
    """
    merged = first.model_copy(deep=True)
    names = (first_name, second_name)
    issues: list[Issue] = []

    for name in HEADER_FIELDS:
        issue = _compare_field(name, getattr(merged, name), getattr(second, name), names)
        if issue:
            issues.append(issue)

    issues += _compare_rows("taxes", merged.taxes, second.taxes, TAX_FIELDS, names)
    issues += _compare_rows("line_items", merged.line_items, second.line_items, LINE_ITEM_FIELDS, names)
    return merged, issues


def agree(a: Field, b: Field) -> bool:
    """True if two readings of one field say the same thing."""
    if a.state is not b.state:
        return False
    if a.state is not State.FOUND:
        return True  # both missing, or both unreadable
    if a.value is not None and b.value is not None:
        if isinstance(a.value, str):
            return text_key(a.value) == text_key(b.value)  # ignore case, spaces, punctuation
        return a.value == b.value  # dates and Decimals: 1450.00 == 1450
    if a.value is None and b.value is None:
        # Both found but neither could be converted, e.g. "03/04/2026".
        # Agree if they read the same text; the ambiguous-format check flags it later.
        return text_key(a.raw or "") == text_key(b.raw or "")
    return False  # one converted, the other did not: they read different text


def _compare_field(path: str, mine: Field, other: Field, names: tuple[str, str]) -> Issue | None:
    """Compare one field. On disagreement, empty `mine.value` and return an issue."""
    if agree(mine, other):
        return None
    mine.value = None
    return Issue(field=path, reason=f"{names[0]} read {_show(mine)}, {names[1]} read {_show(other)}.")


def _compare_rows(
    path: str,
    mine: Taxes | LineItems,
    other: Taxes | LineItems,
    field_names: tuple[str, ...],
    names: tuple[str, str],
) -> list[Issue]:
    """Compare two lists of rows: same state and row count first, then row by row."""
    if mine.state is not other.state or len(mine.items) != len(other.items):
        _clear_rows(mine, field_names)
        reason = f"{names[0]} read {_show_rows(mine)}, {names[1]} read {_show_rows(other)}."
        return [Issue(field=path, reason=reason)]

    issues = []
    for index, (mine_row, other_row) in enumerate(zip(mine.items, other.items)):
        for name in field_names:
            row_path = f"{path}[{index}].{name}"
            issue = _compare_field(row_path, getattr(mine_row, name), getattr(other_row, name), names)
            if issue:
                issues.append(issue)
    return issues


def _clear_rows(rows: Taxes | LineItems, field_names: tuple[str, ...]) -> None:
    """Empty every value in a list whose two readings do not match."""
    for row in rows.items:
        for name in field_names:
            getattr(row, name).value = None


def _show(field: Field) -> str:
    """How a reading appears in an issue: the printed text, or its state."""
    if field.state is State.FOUND:
        return f"'{field.raw}'"
    return field.state.value


def _show_rows(rows: Taxes | LineItems) -> str:
    """How a list reading appears in an issue: its row count, or its state."""
    if rows.state is not State.FOUND:
        return rows.state.value
    count = len(rows.items)
    return f"{count} row" if count == 1 else f"{count} rows"
