"""Checks that every field is usable: unreadable, required fields, ambiguous format."""

import re

from invoiceai.core.normalize import normalize_invoice
from invoiceai.models import Invoice, Issue, State

REQUIRED_FIELDS = ("vendor_name", "invoice_number", "invoice_date", "currency", "total")


class Unreadable:
    """A field or list the models marked `unreadable` always needs a person."""

    name = "unreadable"

    def run(self, invoice: Invoice) -> list[Issue]:
        reason = "Marked unreadable: it is on the invoice but could not be read."
        issues = [Issue(field=path, reason=reason) for path, field in invoice.fields() if field.state is State.UNREADABLE]
        for path, rows in (("taxes", invoice.taxes), ("line_items", invoice.line_items)):
            if rows.state is State.UNREADABLE:
                issues.append(Issue(field=path, reason=reason))
        return issues


class RequiredFields:
    """Vendor, invoice number, invoice date, currency and total must be on the invoice.

    Only `missing` is flagged here; `unreadable` is already flagged by Unreadable.
    """

    name = "required_fields"

    def run(self, invoice: Invoice) -> list[Issue]:
        return [
            Issue(field=name, reason="Required field is missing from the invoice.")
            for name in REQUIRED_FIELDS
            if getattr(invoice, name).state is State.MISSING
        ]


class AmbiguousFormat:
    """Every found field must convert to a value with certainty.

    The printed text is converted again here, not taken from `value`: compare
    empties `value` when the two models disagree, and that is not a format problem.
    """

    name = "ambiguous_format"

    def run(self, invoice: Invoice) -> list[Issue]:
        fresh = normalize_invoice(invoice)
        issues = []
        for (path, field), (_, converted) in zip(invoice.fields(), fresh.fields()):
            if field.state is State.FOUND and converted.value is None:
                issues.append(Issue(field=path, reason=explain_unclear(path, field.raw)))
        return issues


DATE_FIELDS = ("invoice_date", "due_date")
ONE_MARK_THOUSANDS = re.compile(r"^\D*(\d{1,3})([.,])(\d{3})\D*$")  # e.g. ¥30,600 or 1.234


def explain_unclear(path: str, raw: str | None) -> str:
    """Why this printed text has no certain value, and what the reviewer should check."""
    if raw is None:
        return "Marked found, but no text was copied. Check the invoice and type the value."
    name = path.rsplit(".", 1)[-1]
    if name in DATE_FIELDS:
        return f"'{raw}' is unclear: it could be day/month or month/day. Check the date on the invoice and type it."
    if name == "currency":
        return f"'{raw}' is unclear: this symbol is used by more than one currency. Check the invoice and type the 3-letter code."
    one_mark = ONE_MARK_THOUSANDS.match(raw)
    if one_mark:
        whole, mark, rest = one_mark.groups()
        return (
            f"'{raw}' is unclear: the '{mark}' could separate thousands ({whole}{rest}) or be a decimal point "
            f"({whole}.{rest}). Check the invoice and type the number without separators."
        )
    return f"'{raw}' could not be read as a number. Check the invoice and type it."
