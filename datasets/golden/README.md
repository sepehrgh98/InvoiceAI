# Golden set

Real invoices with answer keys written by hand, by reading each invoice. Never copy a value from a model's output.

```
files/   the invoices to test on (the 3 real samples; damaged and broken copies are added later)
keys/    one answer key per file, named <file name>.json, e.g. 01_maple_tech_invoice_sample.pdf.json
```

## How to fill a key

Write each value in its **normalized** form, the same form the pipeline produces. Formatting is never scored, so `$1,450.00` on the invoice is written `"1450.00"`.

| Field | Write it as | Example |
| --- | --- | --- |
| Text: vendor name, invoice number, tax label, description, item code | As printed | `"Atlas Office Supply Co."` |
| Dates | `YYYY-MM-DD` | `"2026-07-22"` |
| Amounts and quantities | Plain number in quotes, dot for decimals, no symbol, no thousands separator | `"1450.00"`, `"5"` |
| Tax rate | Percent as a number, no `%` | `"8.25"` for 8.25% |
| Currency | ISO code | `"USD"`, `"EUR"` |
| Not on the invoice | `null` | `"due_date": null` |
| No tax rows / no line items | Empty list | `"taxes": []` |

Rules:

- Every key must be present, even when its value is `null`. A missing or misspelled key is an error.
- Rows (taxes, line items) go in printed order, top to bottom.
- `item_code` is `null` when the row has none. The `description` does not repeat the item code.
- A quantity printed with a unit (`4 hrs`) is written as the number only (`"4"`).
- `expected_status` is `"approved"` for a clean invoice and `"needs_review"` for a broken copy; `note` says what was planted in a broken copy.

## Row templates

One tax row:

```json
{"label": null, "rate": null, "amount": null}
```

One line-item row:

```json
{"item_code": null, "description": null, "quantity": null, "unit_price": null, "amount": null}
```

## Check your keys

```
pytest tests/evaluation/test_golden_keys.py
```

This loads every key (a typo or a badly written value fails) and checks that every file has a key and every key has a file.
