"""Tests for evaluation/dataset/render.py. No API calls; one test prints with Chrome if it is installed."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pypdfium2
import pytest
from test_validate import GOOD

from evaluation.answer_key import load_key
from evaluation.dataset.cases import Case
from evaluation.dataset.generate import build_spec
from evaluation.dataset.render import (
    file_name,
    format_amount,
    format_date,
    format_number,
    format_plain,
    page_data,
    print_file,
    render_html,
)
from evaluation.dataset.spec import Content, Presentation, Spec, to_key
from invoiceai.core.normalize import parse_amount, parse_date

SILVER = Path(__file__).parents[2] / "datasets" / "silver"
SPECS = sorted((SILVER / "specs").glob("*.json"))


def presentation(**changes) -> Presentation:
    return Presentation(**({"currency_label": "USD", "amount_symbol": "$"} | changes))


def spec(case: Case | None = None, **content_changes) -> Spec:
    case = case or Case("A01", "test")
    return build_spec(case, case.build_presentation(0), Content.model_validate(GOOD | content_changes))


# --- formatting ------------------------------------------------------------------


@pytest.mark.parametrize(
    "number_format, expected",
    [("1,234.56", "1,234,567.89"), ("1.234,56", "1.234.567,89"), ("1 234,56", "1 234 567,89")],
)
def test_format_number(number_format, expected):
    assert format_number(Decimal("1234567.89"), number_format, 2) == expected


def test_format_number_rounds_half_up():
    assert format_number(Decimal("2.5"), "1,234.56", 0) == "3"


def test_format_amount():
    assert format_amount(Decimal("1450"), presentation(), "USD") == "$1,450.00"
    assert format_amount(Decimal("125000"), presentation(amount_symbol="¥"), "JPY") == "¥125,000"
    assert format_amount(Decimal("4250.00"), presentation(), "USD", whole=True) == "$4,250"


def test_format_plain_has_no_thousands_separator():
    assert format_plain(Decimal("1250"), presentation()) == "1250"
    assert format_plain(Decimal("7.5"), presentation(number_format="1.234,56")) == "7,5"
    assert format_plain(Decimal("9.975"), presentation()) == "9.975"


@pytest.mark.parametrize(
    "date_format, expected",
    [
        ("2026-07-22", "2026-04-03"),
        ("22.07.2026", "03.04.2026"),
        ("July 22, 2026", "April 3, 2026"),
        ("22 Jul 2026", "3 Apr 2026"),
        ("03/04/2026", "03/04/2026"),
    ],
)
def test_format_date(date_format, expected):
    assert format_date(date(2026, 4, 3), date_format) == expected


# --- page data ---------------------------------------------------------------------


def test_page_data_formats_every_value():
    data = page_data(spec())

    assert ("Invoice number", "FT-1042") in data["details"]
    assert ("Currency", "USD") in data["details"]
    assert data["rows"][0] == {"code": "HX-12", "description": "Hex key set", "quantity": "3", "unit_price": "$120.00", "amount": "$360.00"}
    assert data["totals"] == [("Subtotal", "$451.00"), ("Sales tax (8.25%)", "$37.21")]
    assert data["total"] == ("Total", "$488.21")


def test_page_data_leaves_out_what_is_not_printed():
    bare = Case("B06", "bare", planted="bare_currency")

    data = page_data(spec(bare, invoice_number=None, due_date=None))

    labels = [label for label, _ in data["details"]]
    assert labels == ["Invoice date"]  # no number, no due date, no currency row


def test_page_data_uses_label_overrides_and_units():
    case = Case("A19", "labels", presentation={"labels": {"invoice_number": "Bill No.", "total": "Amount Due"}, "quantity_unit": "hrs"})

    data = page_data(spec(case))

    assert ("Bill No.", "FT-1042") in data["details"]
    assert data["total"] == ("Amount Due", "$488.21")
    assert data["rows"][0]["quantity"] == "3 hrs"


@pytest.mark.parametrize("template", ["classic", "modern", "compact"])
def test_every_template_prints_the_values_and_escapes_text(template):
    case = Case("A01", "test", presentation={"template": template})

    html = render_html(spec(case, vendor_name="Fjord & Sons <Tools>"))

    assert "Fjord &amp; Sons &lt;Tools&gt;" in html
    for text in ("FT-1042", "$488.21", "Hex key set", "Sales tax (8.25%)", "FICTIONAL SAMPLE"):
        assert text in html


def test_file_name_alternates_pdf_and_png_and_two_pages_is_pdf():
    assert file_name(spec(Case("A01", "odd"))) == "A01.pdf"
    assert file_name(spec(Case("A02", "even"))) == "A02.png"
    assert file_name(spec(Case("A24", "two pages", presentation={"pages": 2}))) == "A24.pdf"


# --- the committed silver set ---------------------------------------------------------


@pytest.mark.parametrize("path", SPECS, ids=lambda path: path.stem)
def test_printed_values_read_back_as_the_key(path):
    """What is printed, normalized by the pipeline, gives the key value: the key matches the picture.

    Except where the printing is unclear on purpose, and yen amounts, which the pipeline
    treats as unclear ("¥30,600": decision 20 flags any 1,234 pattern) - a finding for the eval.
    """
    silver = Spec.model_validate_json(path.read_text(encoding="utf-8"))
    p, key = silver.presentation, to_key(silver, file="")
    unclear_dates = p.date_format == "03/04/2026"
    money = [("subtotal", key.subtotal), ("total", key.total)] + [("", tax.amount) for tax in key.taxes]
    money += [("", value) for line in key.line_items for value in (line.unit_price, line.amount)]

    for name, value in money:
        if value is None or silver.currency == "JPY" or name in p.whole_amounts:
            continue
        assert parse_amount(format_amount(value, p, silver.currency)) == value
    for line in key.line_items:
        assert parse_amount(format_plain(line.quantity, p)) == line.quantity
    for value in (key.invoice_date, key.due_date):
        if value is not None and not unclear_dates:
            assert parse_date(format_date(value, p.date_format)) == value


def test_every_silver_spec_has_a_file_and_a_key():
    for path in SPECS:
        silver = Spec.model_validate_json(path.read_text(encoding="utf-8"))
        name = file_name(silver)
        assert (SILVER / "files" / name).is_file()
        assert load_key(SILVER / "keys" / f"{name}.json") == to_key(silver, file=name)


# --- printing with Chrome ------------------------------------------------------------


@pytest.fixture(scope="module")
def browser():
    playwright_api = pytest.importorskip("playwright.sync_api")
    with playwright_api.sync_playwright() as playwright:
        try:
            chrome = playwright.chromium.launch(channel="chrome")
        except Exception:
            pytest.skip("Google Chrome is not installed")
        yield chrome
        chrome.close()


def test_print_pdf_and_png(browser, tmp_path):
    html = render_html(spec())

    print_file(browser, html, tmp_path / "a.pdf", pages=1)
    print_file(browser, html, tmp_path / "a.png", pages=1)

    assert len(pypdfium2.PdfDocument(tmp_path / "a.pdf")) == 1
    assert (tmp_path / "a.png").read_bytes().startswith(b"\x89PNG")


def test_wrong_page_count_is_an_error(browser, tmp_path):
    with pytest.raises(ValueError, match="expected 2 page"):
        print_file(browser, render_html(spec()), tmp_path / "a.pdf", pages=2)


def test_template_font_unless_the_case_sets_one():
    default = render_html(spec(Case("A01", "classic", presentation={"template": "classic"})))
    chosen = render_html(spec(Case("A21", "font", presentation={"template": "classic", "font": "Courier"})))

    assert "font-family: Georgia" in default
    assert "font-family: Courier, Georgia" in chosen
