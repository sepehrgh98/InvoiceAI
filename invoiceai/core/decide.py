"""Turn the problems found by compare and the checks into the final answer.

Pure function: no files, no API calls. Every field starts high; any field named
in an issue becomes low; any issue at all sends the document to review.
"""

from invoiceai.models import Confidence, Invoice, Issue, Status


def decide(invoice: Invoice, issues: list[Issue]) -> Invoice:
    """Return a copy of the merged invoice with confidence, issues and status set.

    The input is not changed.
    """
    result = invoice.model_copy(deep=True)

    for path, field in result.fields():
        field.confidence = Confidence.LOW if _is_named(path, issues) else Confidence.HIGH

    result.issues = list(issues)
    # Any issue means review, even one that names no field (e.g. an unreadable empty list).
    result.status = Status.NEEDS_REVIEW if issues else Status.APPROVED
    return result


def _is_named(path: str, issues: list[Issue]) -> bool:
    """True if an issue names this field, or the whole list the field belongs to.

    "total" names the field "total"; "line_items" names "line_items[0].amount" and every other row field.
    """
    for issue in issues:
        if path == issue.field or path.startswith(issue.field + "["):
            return True
    return False
