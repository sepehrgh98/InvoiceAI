"""Score one invoice against its answer key. Pure functions: no files, no API calls.

Every field ends as one of three outcomes:

    right          the output gives the key's value (or both say "not on the invoice")
    wrong          the output gives a different value
    sent_to_human  the output gives no answer: unreadable, unclear, or the models disagreed

Values are compared after normalization, never as raw text: text with `text_key`
(the same rule the compare step uses), amounts and dates with ==.
"""

from dataclasses import dataclass
from enum import Enum

from evaluation.answer_key import AnswerKey, LineItemKey, TaxKey
from invoiceai.core.compare import HEADER_FIELDS, LINE_ITEM_FIELDS, TAX_FIELDS
from invoiceai.core.normalize import normalize_invoice, text_key
from invoiceai.models import Confidence, Field, Invoice, LineItems, State, Status, Taxes


class Outcome(str, Enum):
    RIGHT = "right"
    WRONG = "wrong"
    SENT_TO_HUMAN = "sent_to_human"


@dataclass(frozen=True)
class FieldScore:
    """The outcome of one field, with what was expected and what the output had."""

    path: str  # e.g. "total" or "line_items[2].quantity"
    outcome: Outcome
    expected: object  # the key's value; None means "not on the invoice"
    actual: Field | None  # the output field; None when the output has no such row


@dataclass(frozen=True)
class DocumentScore:
    """The score of one invoice: every field, the line-item rows, and the review decision."""

    file: str
    fields: list[FieldScore]
    key_rows: int  # line-item rows in the key
    output_rows: int  # line-item rows in the output
    correct_rows: int  # rows present in both with every field right
    expected_status: Status
    status: Status | None  # None when scoring a single model's reading (component eval)

    def count(self, outcome: Outcome) -> int:
        return sum(1 for field in self.fields if field.outcome is outcome)

    @property
    def positive(self) -> bool:
        """True if the invoice needed a human: it is broken (key says review), or a value is wrong."""
        return self.expected_status is Status.NEEDS_REVIEW or self.count(Outcome.WRONG) > 0

    @property
    def flagged(self) -> bool:
        return self.status is Status.NEEDS_REVIEW

    @property
    def approved_but_wrong(self) -> bool:
        """The error finance pays for: approved although it needed a human."""
        return self.status is Status.APPROVED and self.positive


def score_document(output: Invoice, key: AnswerKey) -> DocumentScore:
    """System eval: score the pipeline's final output, including its status."""
    return _score(output, key, status=output.status)


def score_reading(reading: Invoice, key: AnswerKey) -> DocumentScore:
    """Component eval: score one model's own reading, after the same normalization.

    A reading has no status and no confidence: a "missing" always counts as an answer.
    """
    return _score(normalize_invoice(reading), key, status=None)


def score_field(field: Field, expected: object) -> Outcome:
    """Right, wrong or sent to human, for one field against its key value."""
    if field.value is not None:
        return Outcome.RIGHT if _same(field.value, expected) else Outcome.WRONG
    if field.state is State.MISSING and field.confidence is not Confidence.LOW:
        # The output says "not on the invoice" and means it.
        return Outcome.RIGHT if expected is None else Outcome.WRONG
    # No value: unreadable, unclear (e.g. "03/04/2026"), or a low-confidence "missing".
    return Outcome.SENT_TO_HUMAN


def _score(invoice: Invoice, key: AnswerKey, status: Status | None) -> DocumentScore:
    fields = [_field_score(name, getattr(invoice, name), getattr(key, name)) for name in HEADER_FIELDS]
    tax_scores, _ = _score_rows("taxes", invoice.taxes, key.taxes, TAX_FIELDS)
    item_scores, correct_rows = _score_rows("line_items", invoice.line_items, key.line_items, LINE_ITEM_FIELDS)
    return DocumentScore(
        file=key.file,
        fields=fields + tax_scores + item_scores,
        key_rows=len(key.line_items),
        output_rows=len(invoice.line_items.items),
        correct_rows=correct_rows,
        expected_status=key.expected_status,
        status=status,
    )


def _field_score(path: str, field: Field, expected: object) -> FieldScore:
    return FieldScore(path, score_field(field, expected), expected, field)


def _score_rows(
    name: str,
    rows: Taxes | LineItems,
    keys: list[TaxKey] | list[LineItemKey],
    field_names: tuple[str, ...],
) -> tuple[list[FieldScore], int]:
    """Match rows by position. Returns every field's score and the number of fully right rows.

    A missing or extra row makes every field of that row wrong, unless the output
    marked the whole list unreadable: then the row is sent to a human.
    """
    unmatched = Outcome.SENT_TO_HUMAN if rows.state is State.UNREADABLE else Outcome.WRONG
    scores: list[FieldScore] = []
    correct_rows = 0

    for index in range(max(len(rows.items), len(keys))):
        row = rows.items[index] if index < len(rows.items) else None
        row_key = keys[index] if index < len(keys) else None
        row_scores = []
        for field_name in field_names:
            path = f"{name}[{index}].{field_name}"
            field = getattr(row, field_name) if row is not None else None
            expected = getattr(row_key, field_name) if row_key is not None else None
            if row is not None and row_key is not None:
                row_scores.append(_field_score(path, field, expected))
            else:
                row_scores.append(FieldScore(path, unmatched, expected, field))
        if all(score.outcome is Outcome.RIGHT for score in row_scores):
            correct_rows += 1
        scores += row_scores

    return scores, correct_rows


def _same(actual: object, expected: object) -> bool:
    """True if an output value equals the key value: text ignoring case, spaces and punctuation."""
    if expected is None:
        return False  # the output found a value the invoice does not have
    if isinstance(actual, str):
        return text_key(actual) == text_key(str(expected))
    return actual == expected  # Decimal and date: 1450.00 == 1450
