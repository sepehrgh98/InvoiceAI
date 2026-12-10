"""Code checks on a generated spec. Pure functions: no files, no API calls.

`validate` returns a list of plain-English errors; an empty list means the spec is
kept. Three layers:

    1. the content fits the case: row counts, due date printed or absent
    2. every value is written as a plain number or an ISO date
    3. the math and rules: kind A must have no problem at all, kind B exactly
       the planted one

The math is written here independently of the pipeline's checks on purpose: if a
check has a bug, the test data must not share it.
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from evaluation.answer_key import AnswerKey
from evaluation.dataset.cases import PLANTED, Case
from evaluation.dataset.spec import Spec, to_key

CENT, YEN = Decimal("0.01"), Decimal("1")
MONEY = re.compile(r"\d+\.\d{2}")  # 1450.00
WHOLE = re.compile(r"\d+")  # 125000 (JPY)
NUMBER = re.compile(r"\d+(\.\d+)?")  # 7.5, 8.25
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
REQUIRED = ("vendor_name", "invoice_number", "invoice_date", "subtotal", "total")
MIN_PLANTED_GAP = Decimal("1.00")  # a planted math mistake must be clearly wrong, not a rounding cent


@dataclass(frozen=True)
class Problem:
    """One broken rule. `gap` is how far off a sum is (printed minus correct), for math rules."""

    rule: str  # e.g. "total", "line_math", "required_vendor_name"
    message: str
    gap: Decimal | None = None


def validate(spec: Spec, case: Case) -> list[str]:
    """Every reason to reject the spec. Empty means it is valid for its case."""
    errors = _check_case(spec, case) + _check_formats(spec)
    if errors:
        return errors  # the math needs well-written values
    key = to_key(spec, file="spec")
    return _check_positive(key) + _check_planted(case, key, find_problems(key))


def find_problems(key: AnswerKey) -> list[Problem]:
    """Every rule the invoice breaks: required fields, line math, line sum, tax math, total, dates."""
    unit = YEN if key.currency == "JPY" else CENT
    problems = [Problem(f"required_{name}", f"{name} is missing") for name in REQUIRED if getattr(key, name) is None]

    for index, line in enumerate(key.line_items):
        if None in (line.description, line.quantity, line.unit_price, line.amount):
            problems.append(Problem("line_values", f"line {index + 1}: description, quantity, unit price and amount are all needed"))
            continue
        correct = _round(line.quantity * line.unit_price, unit)
        if line.amount != correct:
            problems.append(Problem("line_math", f"line {index + 1}: {line.quantity} x {line.unit_price} = {correct}, not {line.amount}", line.amount - correct))

    if key.subtotal is not None and key.line_items and all(line.amount is not None for line in key.line_items):
        correct = sum(line.amount for line in key.line_items)
        if key.subtotal != correct:
            problems.append(Problem("line_sum", f"the line amounts add up to {correct}, not the subtotal {key.subtotal}", key.subtotal - correct))

    for index, tax in enumerate(key.taxes):
        if tax.label is None or tax.amount is None:
            problems.append(Problem("tax_values", f"tax {index + 1}: label and amount are needed"))
            continue
        if tax.rate is not None and key.subtotal is not None:
            correct = _round(key.subtotal * tax.rate / 100, unit)
            if tax.amount != correct:
                problems.append(Problem("tax_math", f"tax {index + 1}: {tax.rate}% of {key.subtotal} = {correct}, not {tax.amount}", tax.amount - correct))

    if key.subtotal is not None and key.total is not None and all(tax.amount is not None for tax in key.taxes):
        correct = key.subtotal + sum(tax.amount for tax in key.taxes)
        if key.total != correct:
            problems.append(Problem("total", f"subtotal plus taxes is {correct}, not the total {key.total}", key.total - correct))

    if key.invoice_date and key.due_date and key.due_date < key.invoice_date:
        problems.append(Problem("dates", f"the due date {key.due_date} is before the invoice date {key.invoice_date}"))

    return problems


def _check_case(spec: Spec, case: Case) -> list[str]:
    """The content fits what the case asked for."""
    content, errors = spec.content, []
    low, high = case.line_rows
    if not low <= len(content.line_items) <= high:
        errors.append(f"needs {low} to {high} line items, has {len(content.line_items)}")
    low, high = case.tax_rows
    if not low <= len(content.taxes) <= high:
        errors.append(f"needs {low} to {high} tax rows, has {len(content.taxes)}")
    if case.due_date == "printed" and content.due_date is None:
        errors.append("needs a due date")
    if case.due_date == "absent" and content.due_date is not None:
        errors.append("must not have a due date (set it to null)")
    return errors


def _check_formats(spec: Spec) -> list[str]:
    """Every value is plain: amounts like 1450.00 (whole for JPY), numbers like 7.5, dates like 2026-07-22."""
    content, errors = spec.content, []
    money = WHOLE if spec.currency == "JPY" else MONEY
    example = "125000" if spec.currency == "JPY" else "1450.00"

    texts = {"vendor_name": content.vendor_name, "invoice_number": content.invoice_number}
    values = [("subtotal", content.subtotal, money), ("total", content.total, money)]
    for index, tax in enumerate(content.taxes, 1):
        texts[f"tax {index} label"] = tax.label
        values += [(f"tax {index} rate", tax.rate, NUMBER), (f"tax {index} amount", tax.amount, money)]
    for index, line in enumerate(content.line_items, 1):
        texts[f"line {index} description"] = line.description
        texts[f"line {index} item code"] = line.item_code
        values += [
            (f"line {index} quantity", line.quantity, NUMBER),
            (f"line {index} unit price", line.unit_price, money),
            (f"line {index} amount", line.amount, money),
        ]

    errors += [f"{name}: use null, not empty text" for name, text in texts.items() if text is not None and not text.strip()]
    for name, text, pattern in values:
        if text is not None and not pattern.fullmatch(text):
            errors.append(f"{name}: '{text}' must be a plain number like {example if pattern is money else '7.5'}")
    for name in ("invoice_date", "due_date"):
        text = getattr(content, name)
        if text is not None and not _is_iso_date(text):
            errors.append(f"{name}: '{text}' must be a real date written like 2026-07-22")
    return errors


def _check_positive(key: AnswerKey) -> list[str]:
    """A real invoice asks for money: the subtotal and total are above zero."""
    errors = []
    for name in ("subtotal", "total"):
        amount = getattr(key, name)
        if amount is not None and amount <= 0:
            errors.append(f"{name} must be above zero")
    return errors


def _check_planted(case: Case, key: AnswerKey, problems: list[Problem]) -> list[str]:
    """Kind A: no problem at all. Kind B: exactly the planted problem, or the planted condition."""
    if case.planted is None:
        return [problem.message for problem in problems]

    rule = PLANTED[case.planted].rule
    if rule is None:  # the mistake is in the printing: the content itself must be clean
        return [problem.message for problem in problems] + _check_condition(case.planted, key)

    found = ", ".join(problem.message for problem in problems) or "none"
    if len(problems) != 1 or problems[0].rule != rule:
        return [f"must have exactly one '{rule}' mistake and nothing else wrong; found: {found}"]
    gap = problems[0].gap
    if gap is not None and abs(gap) < MIN_PLANTED_GAP:
        return [f"the planted mistake is off by only {abs(gap)}; make it off by at least {MIN_PLANTED_GAP}"]
    return []


def _check_condition(planted: str, key: AnswerKey) -> list[str]:
    """Extra conditions for mistakes made by the printing, so the printed value really is unclear."""
    if planted == "unclear_date":
        day = key.invoice_date  # None is already reported as a missing required field
        if day is not None and (day.day > 12 or day.day == day.month):
            return [f"the invoice date {day} must have a day from 1 to 12 that differs from the month, so 03/04 style is ambiguous"]
    if planted == "unclear_amount":
        amount = key.subtotal
        if amount is not None and (amount != amount.to_integral_value() or not 1000 <= amount <= 999999):
            return [f"the subtotal {key.subtotal} must be a whole number from 1000 to 999999"]
    return []


def _round(amount: Decimal, unit: Decimal) -> Decimal:
    """Round half up: to cents, or to whole yen."""
    return amount.quantize(unit, rounding=ROUND_HALF_UP)


def _is_iso_date(text: str) -> bool:
    if not ISO_DATE.fullmatch(text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True
