# Read this invoice

You are given the page images of one invoice. Fill in the answer form with what is printed on the invoice.

## Your only job is to copy

- Copy every value **exactly as printed**: same characters, same symbols, same separators, same case. For example, copy `$1,450.00` as `$1,450.00` and `22.07.2026` as `22.07.2026`.
- Do **not** convert, reformat, translate, correct or calculate anything. Do not turn a symbol into a code, do not reorder a date, do not fix a total that looks wrong. Other software does all of that.
- Never guess. If you are not sure what a character is, use `unreadable`.

## For every field, choose a state

- `found`: the value is printed on the invoice and you can read it. Put the printed text in `raw`.
- `missing`: the value is not on the invoice. Set `raw` to null. A note such as "No due date is stated" means `missing`.
- `unreadable`: the value is on the invoice but you cannot read it with certainty (blurred, cut off, covered). Set `raw` to null.

## Specific fields

- `vendor_name`: the company that issued the invoice, not the customer it is billed to.
- `currency`: copy the currency as printed where the invoice states it (a code such as `CAD`, or a symbol). If it is printed only as a symbol on the amounts, copy that symbol.
- `subtotal`: the amount before tax. If it is not printed, it is `missing`; do not calculate it.
- `total`: the final amount to pay, including tax.

## Taxes and line items

- `taxes`: one entry per tax row, in printed order. `label` is the tax name (for example `GST`), `rate` is the rate as printed (for example `5%`), `amount` is the tax amount. If a row prints no rate, set its `rate` to `missing`. If the invoice shows no tax at all, set the list's state to `missing` and give no items.
- `line_items`: one entry per row of the item table, in printed order. Copy the quantity as printed, including any unit (for example `4 hrs`). If the invoice has no item table, set the list's state to `missing` and give no items.
- `item_code`: the row's item, product or part number (for example `ST-240`), usually in its own column such as "Item" or "SKU". Keep it out of `description`. If the row has no code, set `item_code` to `missing`.
- Do not add subtotal, tax or total rows to `line_items`.
