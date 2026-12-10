"""Tests for evaluation/dataset/validate.py, on hand-made specs. No API calls."""

import copy

from evaluation.dataset.cases import Case
from evaluation.dataset.spec import Content
from evaluation.dataset.validate import validate
from evaluation.dataset.generate import build_spec

# A correct invoice: 3 x 120.00 + 2 x 45.50 = 451.00; 8.25% tax = 37.2075 -> 37.21; total 488.21.
GOOD = {
    "vendor_name": "Fjordline Tools AS",
    "vendor_address": "12 Harbour Road\nBergen",
    "customer_name": "Lumen Bakery",
    "customer_address": "4 Mill Lane\nLeeds",
    "invoice_number": "FT-1042",
    "invoice_date": "2026-07-15",
    "due_date": "2026-08-14",
    "subtotal": "451.00",
    "taxes": [{"label": "Sales tax", "rate": "8.25", "amount": "37.21"}],
    "total": "488.21",
    "line_items": [
        {"item_code": "HX-12", "description": "Hex key set", "quantity": "3", "unit_price": "120.00", "amount": "360.00"},
        {"item_code": None, "description": "Delivery", "quantity": "2", "unit_price": "45.50", "amount": "91.00"},
    ],
}


def content(**changes) -> dict:
    data = copy.deepcopy(GOOD)
    data.update(changes)
    return data


def check(data: dict, case: Case | None = None) -> list[str]:
    case = case or Case("T01", "test")
    return validate(build_spec(case, case.build_presentation(0), Content.model_validate(data)), case)


def line(quantity: str, unit_price: str, amount: str) -> dict:
    return {"item_code": None, "description": "Item", "quantity": quantity, "unit_price": unit_price, "amount": amount}


# --- kind A: everything must be right -----------------------------------------


def test_correct_invoice_passes():
    assert check(content()) == []


def test_wrong_line_amount():
    data = content()
    data["line_items"][0]["amount"] = "350.00"

    errors = check(data)

    assert any("line 1: 3 x 120.00 = 360.00, not 350.00" in error for error in errors)


def test_wrong_subtotal():
    errors = check(content(subtotal="450.00", taxes=[{"label": "Sales tax", "rate": "8.25", "amount": "37.13"}], total="487.13"))

    assert errors == ["the line amounts add up to 451.00, not the subtotal 450.00"]


def test_tax_rounds_half_up():
    # 8.25% of 451.00 = 37.2075: 37.21 is right, 37.20 is not.
    errors = check(content(taxes=[{"label": "Sales tax", "rate": "8.25", "amount": "37.20"}], total="488.20"))

    assert errors == ["tax 1: 8.25% of 451.00 = 37.21, not 37.20"]


def test_wrong_total():
    assert check(content(total="489.21")) == ["subtotal plus taxes is 488.21, not the total 489.21"]


def test_missing_required_field():
    assert check(content(vendor_name=None)) == ["vendor_name is missing"]


def test_due_date_before_invoice_date():
    assert check(content(due_date="2026-07-01")) == ["the due date 2026-07-01 is before the invoice date 2026-07-15"]


def test_formatted_amount_is_rejected_before_any_math():
    errors = check(content(subtotal="$451.00"))

    assert errors == ["subtotal: '$451.00' must be a plain number like 1450.00"]


def test_date_must_be_iso_and_real():
    assert check(content(invoice_date="15.07.2026")) == ["invoice_date: '15.07.2026' must be a real date written like 2026-07-22"]
    assert check(content(due_date="2026-02-30")) == ["due_date: '2026-02-30' must be a real date written like 2026-07-22"]


def test_empty_text_must_be_null():
    assert check(content(invoice_number=" ")) == ["invoice_number: use null, not empty text"]


def test_jpy_amounts_must_be_whole():
    jpy = Case("T02", "yen", currency="JPY", tax_rows=(0, 0))
    good = content(subtotal="1500", taxes=[], total="1500", line_items=[line("3", "500", "1500")])

    assert check(good, jpy) == []
    assert "line 1 unit price: '500.00' must be a plain number like 125000" in check(
        content(subtotal="1500", taxes=[], total="1500", line_items=[line("3", "500.00", "1500")]), jpy
    )


# --- the case's own rules -------------------------------------------------------


def test_row_counts_must_fit_the_case():
    long_table = Case("T03", "long table", line_rows=(15, 20))

    assert check(content(), long_table) == ["needs 15 to 20 line items, has 2"]


def test_tax_rows_must_fit_the_case():
    no_tax = Case("T04", "no tax", tax_rows=(0, 0))

    assert check(content(), no_tax) == ["needs 0 to 0 tax rows, has 1"]


def test_due_date_printed_or_absent():
    assert check(content(due_date=None), Case("T05", "due", due_date="printed")) == ["needs a due date"]
    assert check(content(), Case("T06", "no due", due_date="absent")) == ["must not have a due date (set it to null)"]


# --- kind B: exactly the planted mistake ---------------------------------------


def test_planted_total_mistake_passes():
    assert check(content(total="498.21"), Case("B90", "bad total", planted="bad_total")) == []


def test_planted_case_without_the_mistake_fails():
    errors = check(content(), Case("B90", "bad total", planted="bad_total"))

    assert errors == ["must have exactly one 'total' mistake and nothing else wrong; found: none"]


def test_planted_case_with_a_second_mistake_fails():
    data = content(total="498.21")
    data["line_items"][1]["amount"] = "92.00"

    errors = check(data, Case("B90", "bad total", planted="bad_total"))

    assert len(errors) == 1 and errors[0].startswith("must have exactly one 'total' mistake")


def test_planted_mistake_must_be_at_least_one_unit_off():
    errors = check(content(total="488.71"), Case("B90", "bad total", planted="bad_total"))

    assert errors == ["the planted mistake is off by only 0.50; make it off by at least 1.00"]


def test_planted_missing_invoice_number():
    assert check(content(invoice_number=None), Case("B91", "no number", planted="missing_invoice_number")) == []


def test_printing_mistake_needs_clean_content():
    clash = Case("B92", "clash", planted="currency_clash", presentation={"amount_symbol": "€"})

    assert check(content(), clash) == []
    assert check(content(total="489.21"), clash) == ["subtotal plus taxes is 488.21, not the total 489.21"]


def test_unclear_date_needs_a_day_that_could_be_a_month():
    unclear = Case("B93", "unclear date", planted="unclear_date", due_date="absent")

    assert check(content(invoice_date="2026-04-03", due_date=None), unclear) == []
    assert len(check(content(invoice_date="2026-04-15", due_date=None), unclear)) == 1  # 15 cannot be a month
    assert len(check(content(invoice_date="2026-04-04", due_date=None), unclear)) == 1  # 04/04 reads the same both ways


def test_unclear_amount_needs_a_whole_subtotal_over_1000():
    unclear = Case("B94", "unclear amount", planted="unclear_amount", tax_rows=(0, 0))

    assert check(content(subtotal="4250.00", taxes=[], total="4250.00", line_items=[line("1", "4250.00", "4250.00")]), unclear) == []
    assert check(content(subtotal="451.00", taxes=[], total="451.00"), unclear) == [
        "the subtotal 451.00 must be a whole number from 1000 to 999999"
    ]


def test_amounts_must_be_above_zero():
    no_lines = Case("T07", "no lines", line_rows=(0, 0), tax_rows=(0, 0))

    errors = check(content(subtotal="0.00", taxes=[], total="0.00", line_items=[]), no_lines)

    assert errors == ["subtotal must be above zero", "total must be above zero"]
