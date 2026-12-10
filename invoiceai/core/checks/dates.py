"""Check that the dates make sense."""

from datetime import date

from invoiceai.models import Invoice, Issue


class Dates:
    """Due date on or after the invoice date; invoice date not in the future.

    `today` can be fixed for tests; by default it is the real date when the check runs.
    """

    name = "dates"

    def __init__(self, today: date | None = None):
        self.today = today

    def run(self, invoice: Invoice) -> list[Issue]:
        today = self.today or date.today()
        invoice_date, due_date = invoice.invoice_date.value, invoice.due_date.value
        issues = []
        if invoice_date is not None and invoice_date > today:
            issues.append(Issue(field="invoice_date", reason=f"Invoice date {invoice_date} is in the future."))
        if invoice_date is not None and due_date is not None and due_date < invoice_date:
            reason = f"Due date {due_date} is before the invoice date {invoice_date}."
            issues.append(Issue(field="due_date", reason=reason))
        return issues
