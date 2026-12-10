"""Render the silver specs: spec -> HTML template -> PDF or PNG, plus its answer key.

All formatting is done here in plain functions (numbers, dates, labels); the
templates only place the ready-made text. The same content goes into the key,
so the key is exact by construction.

Odd case numbers become PDFs, even ones PNGs; a 2-page invoice is always a PDF.
Printing uses the installed Google Chrome through Playwright.

    python -m evaluation.dataset.render
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pypdfium2
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from playwright.sync_api import Browser, sync_playwright

from evaluation.answer_key import save_key
from evaluation.dataset.spec import DateFormat, NumberFormat, Presentation, Spec, to_key

SILVER = Path("datasets/silver")
TEMPLATES = Path(__file__).parent / "templates"
A4_WIDTH, A4_HEIGHT = 794, 1123  # CSS pixels at 96 DPI
PNG_SCALE = 2  # PNG pixels per CSS pixel: about 190 DPI, close to the pipeline's 200
COLOURS = ("#2f5d50", "#1f4e79", "#7a3b2e", "#4b3f72", "#8a5a00")  # header colours for the modern template

SEPARATORS = {"1,234.56": (",", "."), "1.234,56": (".", ","), "1 234,56": (" ", ",")}  # thousands, decimal
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")
DEFAULT_LABELS = {
    "invoice_number": "Invoice number",
    "invoice_date": "Invoice date",
    "due_date": "Due date",
    "currency": "Currency",
    "subtotal": "Subtotal",
    "total": "Total",
}


# --- Formatting --------------------------------------------------------------


def format_number(value: Decimal, number_format: NumberFormat, decimals: int) -> str:
    """1234.5 with "1.234,56" and 2 decimals -> "1.234,50". Rounds half up."""
    rounded = value.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    text = f"{rounded:,.{decimals}f}"  # always "1,234.50" first
    thousands, decimal_mark = SEPARATORS[number_format]
    return text.replace(",", "\0").replace(".", decimal_mark).replace("\0", thousands)


def format_amount(value: Decimal, presentation: Presentation, currency: str, whole: bool = False) -> str:
    """Money with its symbol: "$1,450.00", "€1.450,00", "¥125,000". Whole yen, or no decimals when asked."""
    decimals = 0 if whole or currency == "JPY" else 2
    return presentation.amount_symbol + format_number(value, presentation.number_format, decimals)


def format_plain(value: Decimal, presentation: Presentation) -> str:
    """A quantity or rate: its own decimals and no thousands separator. 1250 -> "1250", 7.5 -> "7,5" in a comma format.

    No separator on purpose: "1,250" would be an unclear value (1250 or 1.25?) that the case did not plan.
    """
    _, decimal_mark = SEPARATORS[presentation.number_format]
    return f"{value:f}".replace(".", decimal_mark)


def format_date(value: date, date_format: DateFormat) -> str:
    """2026-07-22 in one of the five printed styles."""
    if date_format == "22.07.2026":
        return f"{value.day:02d}.{value.month:02d}.{value.year}"
    if date_format == "July 22, 2026":
        return f"{MONTHS[value.month - 1]} {value.day}, {value.year}"
    if date_format == "22 Jul 2026":
        return f"{value.day} {MONTHS[value.month - 1][:3]} {value.year}"
    if date_format == "03/04/2026":  # day/month: ambiguous on purpose when the day is 12 or less
        return f"{value.day:02d}/{value.month:02d}/{value.year}"
    return value.isoformat()


# --- From spec to page ------------------------------------------------------------


def page_data(spec: Spec) -> dict:
    """Everything the template prints, already formatted as text."""
    p, key = spec.presentation, to_key(spec, file="")
    labels = DEFAULT_LABELS | p.labels

    def money(value: Decimal | None, name: str = "") -> str:
        return "" if value is None else format_amount(value, p, spec.currency, whole=name in p.whole_amounts)

    details = []
    if key.invoice_number is not None:
        details.append((labels["invoice_number"], key.invoice_number))
    if key.invoice_date is not None:
        details.append((labels["invoice_date"], format_date(key.invoice_date, p.date_format)))
    if key.due_date is not None:
        details.append((labels["due_date"], format_date(key.due_date, p.date_format)))
    if p.currency_label is not None:
        details.append((labels["currency"], p.currency_label))

    unit = f" {p.quantity_unit}" if p.quantity_unit else ""
    rows = [
        {
            "code": line.item_code or "",
            "description": line.description or "",
            "quantity": format_plain(line.quantity, p) + unit if line.quantity is not None else "",
            "unit_price": money(line.unit_price),
            "amount": money(line.amount),
        }
        for line in key.line_items
    ]

    totals = [(labels["subtotal"], money(key.subtotal, "subtotal"))]
    for tax in key.taxes:
        label = tax.label + (f" ({format_plain(tax.rate, p)}%)" if tax.rate is not None else "")
        totals.append((label, money(tax.amount)))
    total = (labels["total"], money(key.total, "total"))

    return {
        "font": p.font,
        "colour": COLOURS[int(spec.case_id[1:]) % len(COLOURS)],
        "vendor_name": key.vendor_name or "",
        "vendor_address": spec.content.vendor_address.split("\n"),
        "customer_name": spec.content.customer_name,
        "customer_address": spec.content.customer_address.split("\n"),
        "details": details,
        "rows": rows,
        "show_codes": any(row["code"] for row in rows),
        "totals": totals,
        "total": total,
        "totals_on_top": p.totals_on_top,
        "payment_terms": p.payment_terms or "",
    }


def render_html(spec: Spec) -> str:
    """The invoice as an HTML page, from its template."""
    environment = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=True, undefined=StrictUndefined)
    return environment.get_template(f"{spec.presentation.template}.html").render(**page_data(spec))


def file_name(spec: Spec) -> str:
    """A01.pdf, A02.png, ...: odd numbers PDF, even PNG; a 2-page invoice is always a PDF."""
    pdf = spec.presentation.pages == 2 or int(spec.case_id[1:]) % 2 == 1
    return f"{spec.case_id}{'.pdf' if pdf else '.png'}"


# --- Printing -------------------------------------------------------------------


def print_file(browser: Browser, html: str, path: Path, pages: int) -> None:
    """Print the HTML to PDF or PNG, and check it has the expected number of pages."""
    context = browser.new_context(viewport={"width": A4_WIDTH, "height": A4_HEIGHT}, device_scale_factor=PNG_SCALE)
    page = context.new_page()
    page.set_content(html, wait_until="load")
    try:
        if path.suffix == ".pdf":
            path.write_bytes(page.pdf(format="A4", print_background=True, prefer_css_page_size=True))
            found = len(pypdfium2.PdfDocument(path))
            if found != pages:
                raise ValueError(f"{path.name}: expected {pages} page(s), the PDF has {found}")
        else:
            height = page.evaluate("document.documentElement.scrollHeight")
            if height > A4_HEIGHT:
                raise ValueError(f"{path.name}: the page is {height}px tall, more than one A4 page ({A4_HEIGHT}px)")
            page.screenshot(path=path, full_page=True)
    finally:
        context.close()


def render_all(silver: Path = SILVER) -> list[str]:
    """Render every spec to silver/files/ and write its key to silver/keys/. Returns the file names."""
    (silver / "files").mkdir(parents=True, exist_ok=True)
    (silver / "keys").mkdir(parents=True, exist_ok=True)
    specs = [Spec.model_validate_json(path.read_text(encoding="utf-8")) for path in sorted((silver / "specs").glob("*.json"))]
    made = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")  # the installed Google Chrome
        try:
            for spec in specs:
                name = file_name(spec)
                print_file(browser, render_html(spec), silver / "files" / name, spec.presentation.pages)
                save_key(to_key(spec, file=name), silver / "keys" / f"{name}.json")
                made.append(name)
        finally:
            browser.close()
    return made


if __name__ == "__main__":
    for name in render_all():
        print(f"wrote {name}")
