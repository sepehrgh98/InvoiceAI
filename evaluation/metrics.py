"""The metric formulas. Pure functions: no files, no API calls.

Field level (over every field of every invoice):
    accuracy   right / all fields
    precision  right / fields filled in (right + wrong)
    coverage   fields filled in / all fields

Line items (rows matched by position; a row is correct when every field in it is right):
    precision  correct rows / rows in the output
    recall     correct rows / rows in the key

Review flag (positive = the invoice needed a human: broken, or a value is wrong):
    recall              flagged positives / all positives
    precision           flagged positives / all flagged
    false alarm rate    flagged negatives / all negatives
    approved-but-wrong  positives approved / all approved   (the headline)
    automation          approved / all invoices

A ratio with nothing to divide by is None, shown as "–" in the report.
"""

from dataclasses import dataclass
from decimal import Decimal

from evaluation.score import DocumentScore, Outcome

# (key, column title), in report order. The headline first.
METRICS = (
    ("approved_but_wrong", "Approved but wrong"),
    ("recall", "Recall"),
    ("precision", "Precision"),
    ("false_alarm", "False alarms"),
    ("automation", "Automation"),
    ("f1", "F1"),
    ("field_precision", "Field precision"),
    ("field_coverage", "Field coverage"),
    ("field_accuracy", "Field accuracy"),
    ("line_f1", "Line-item F1"),
    ("cost", "$ / invoice"),
    ("latency", "s / invoice"),
)


@dataclass(frozen=True)
class Measured:
    """One invoice as scored, with what it cost and how long it took."""

    score: DocumentScore
    cost_usd: Decimal
    latency_ms: int


def ratio(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def f1(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None:
        return None
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def field_metrics(scores: list[DocumentScore]) -> dict[str, float | None]:
    right = sum(score.count(Outcome.RIGHT) for score in scores)
    wrong = sum(score.count(Outcome.WRONG) for score in scores)
    total = sum(len(score.fields) for score in scores)
    return {
        "field_accuracy": ratio(right, total),
        "field_precision": ratio(right, right + wrong),
        "field_coverage": ratio(right + wrong, total),
    }


def line_metrics(scores: list[DocumentScore]) -> dict[str, float | None]:
    correct = sum(score.correct_rows for score in scores)
    precision = ratio(correct, sum(score.output_rows for score in scores))
    recall = ratio(correct, sum(score.key_rows for score in scores))
    return {"line_precision": precision, "line_recall": recall, "line_f1": f1(precision, recall)}


def flag_metrics(scores: list[DocumentScore]) -> dict[str, float | None]:
    positives = [score for score in scores if score.positive]
    negatives = [score for score in scores if not score.positive]
    flagged = [score for score in scores if score.flagged]
    approved = [score for score in scores if not score.flagged]
    caught = sum(1 for score in positives if score.flagged)
    recall = ratio(caught, len(positives))
    precision = ratio(caught, len(flagged))
    return {
        "approved_but_wrong": ratio(sum(1 for score in approved if score.positive), len(approved)),
        "recall": recall,
        "precision": precision,
        "false_alarm": ratio(sum(1 for score in negatives if score.flagged), len(negatives)),
        "automation": ratio(len(approved), len(scores)),
        "f1": f1(precision, recall),
    }


def summarize(measured: list[Measured]) -> dict[str, float | None]:
    """Every metric for one set of invoices (one row of one run)."""
    scores = [item.score for item in measured]
    count = len(measured)
    return (
        field_metrics(scores)
        | line_metrics(scores)
        | flag_metrics(scores)
        | {
            "cost": float(sum(item.cost_usd for item in measured)) / count if count else None,
            "latency": sum(item.latency_ms for item in measured) / count / 1000 if count else None,
        }
    )
