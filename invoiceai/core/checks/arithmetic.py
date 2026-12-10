"""Checks that the numbers add up: line math, line sum, tax math, total.

Money math uses Decimal and rounds to cents half up: 119.625 -> 119.63.
A check runs only when all its inputs have a value; otherwise it is skipped.
"""

from decimal import ROUND_HALF_UP, Decimal

from invoiceai.models import Invoice, Issue, State

CENT = Decimal("0.01")
TOLERANCE = Decimal("0.01")


def to_cents(amount: Decimal) -> Decimal:
    """Round to cents, half up."""
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def close(a: Decimal, b: Decimal) -> bool:
    """Equal within one cent."""
    return abs(a - b) <= TOLERANCE


def money(amount: Decimal) -> str:
    """1450 -> '1,450.00', for messages."""
    return f"{amount:,.2f}"


class LineMath:
    """Quantity x unit price = line amount, for every row."""

    name = "line_math"

    def run(self, invoice: Invoice) -> list[Issue]:
        issues = []
        for index, item in enumerate(invoice.line_items.items):
            quantity, price, amount = item.quantity.value, item.unit_price.value, item.amount.value
            if quantity is None or price is None or amount is None:
                continue
            expected = to_cents(quantity * price)
            if not close(expected, amount):
                reason = (
                    f"Quantity {quantity} x unit price {money(price)} = {money(expected)}, "
                    f"but the line amount is {money(amount)}."
                )
                issues.append(Issue(field=f"line_items[{index}].amount", reason=reason))
        return issues


class LineSum:
    """The line amounts add up to the subtotal."""

    name = "line_sum"

    def run(self, invoice: Invoice) -> list[Issue]:
        amounts = [item.amount.value for item in invoice.line_items.items]
        subtotal = invoice.subtotal.value
        if not amounts or None in amounts or subtotal is None:
            return []
        line_total = sum(amounts)
        if close(line_total, subtotal):
            return []
        reason = f"Line amounts add up to {money(line_total)}, but the subtotal is {money(subtotal)}."
        return [Issue(field="subtotal", reason=reason)]


class TaxMath:
    """Subtotal x rate = tax amount, for every tax row that prints a rate."""

    name = "tax_math"

    def run(self, invoice: Invoice) -> list[Issue]:
        subtotal = invoice.subtotal.value
        if subtotal is None:
            return []
        issues = []
        for index, tax in enumerate(invoice.taxes.items):
            rate, amount = tax.rate.value, tax.amount.value
            if rate is None or amount is None:
                continue
            expected = to_cents(subtotal * rate / 100)
            if not close(expected, amount):
                reason = (
                    f"Subtotal {money(subtotal)} x {rate}% = {money(expected)}, "
                    f"but the tax amount is {money(amount)}."
                )
                issues.append(Issue(field=f"taxes[{index}].amount", reason=reason))
        return issues


class Total:
    """Subtotal + all taxes = total. No taxes on the invoice counts as zero tax."""

    name = "total"

    def run(self, invoice: Invoice) -> list[Issue]:
        subtotal, total = invoice.subtotal.value, invoice.total.value
        if subtotal is None or total is None:
            return []
        if invoice.taxes.state is State.MISSING:
            tax_amounts = []
        elif invoice.taxes.state is State.FOUND:
            tax_amounts = [tax.amount.value for tax in invoice.taxes.items]
            if None in tax_amounts:
                return []
        else:
            return []  # taxes unreadable: flagged by Unreadable
        expected = subtotal + sum(tax_amounts)
        if close(expected, total):
            return []
        reason = (
            f"Subtotal {money(subtotal)} + taxes {money(sum(tax_amounts))} = {money(expected)}, "
            f"but the total is {money(total)}."
        )
        return [Issue(field="total", reason=reason)]
