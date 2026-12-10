# InvoiceAI evaluation report

Split: **dev**. Setup: **reference** (two models read in parallel and are compared field by field). Generated 2026-12-10 from `results/runs/reference/` by `invoiceai-eval report`.

Rows: **Reference** is the pipeline as built. **<model> alone** replays that model's own readings from the same run in single-reader mode (same readings, no second model, no extra API call). A field is right, wrong, or sent to a human (left empty on purpose; not counted as wrong). Golden values are the mean over its runs, with the min–max range when the runs differ.

## 1. Summary

### Silver dev: 10 invoices × 1 run

| Row | Approved but wrong | Recall | Precision | False alarms | Automation | F1 | Field precision | Field coverage | Field accuracy | Line-item F1 | $ / invoice | s / invoice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Reference | 0.0% | 100.0% | 100.0% | 0.0% | 60.0% | 100.0% | 100.0% | 99.1% | 99.1% | 100.0% | $0.0287 | 4.4 |
| claude-sonnet-5-5 alone | 0.0% | 100.0% | 100.0% | 0.0% | 60.0% | 100.0% | 100.0% | 99.1% | 99.1% | 100.0% | $0.0274 | 4.4 |
| claude-haiku-5-5 alone | 0.0% | 100.0% | 100.0% | 0.0% | 60.0% | 100.0% | 100.0% | 99.1% | 99.1% | 100.0% | $0.0014 | 2.9 |

Each model's own reading (component eval, all runs together):

| Model | Field accuracy | Line-item F1 |
| --- | --- | --- |
| claude-sonnet-5-5 | 99.6% | 100.0% |
| claude-haiku-5-5 | 99.6% | 100.0% |

## 2. Per-field accuracy

Share of fields right. Reference is the final output; the other columns are each model's own reading.

### Silver dev

| Field | Reference | claude-sonnet-5-5 reading | claude-haiku-5-5 reading |
| --- | --- | --- | --- |
| vendor_name | 100.0% | 100.0% | 100.0% |
| invoice_number | 90.0% | 100.0% | 100.0% |
| invoice_date | 100.0% | 100.0% | 100.0% |
| due_date | 100.0% | 100.0% | 100.0% |
| currency | 90.0% | 90.0% | 90.0% |
| subtotal | 100.0% | 100.0% | 100.0% |
| taxes.amount | 100.0% | 100.0% | 100.0% |
| taxes.label | 100.0% | 100.0% | 100.0% |
| taxes.rate | 100.0% | 100.0% | 100.0% |
| total | 100.0% | 100.0% | 100.0% |
| line_items.amount | 100.0% | 100.0% | 100.0% |
| line_items.description | 100.0% | 100.0% | 100.0% |
| line_items.item_code | 100.0% | 100.0% | 100.0% |
| line_items.quantity | 100.0% | 100.0% | 100.0% |
| line_items.unit_price | 100.0% | 100.0% | 100.0% |

## 3. Error list

Every wrong field, every invoice approved although it needed a human, and every false alarm.

### Silver dev

No errors.

## 4. Dataset notes

- **Golden:** 18 invoices: 3 real samples, 12 damaged copies (blur, tilt, noise, low resolution), 3 broken copies (one printed number changed). Keys written by hand.
- **Silver:** 40 generated invoices (25 tricky but correct, 15 with one planted mistake), split 10 dev / 30 test. Keys exact by construction.
- **Generation:** 41 calls to gpt-6.2-sol for 40 specs, 1 regenerated after failing validation (A15), $0.26.
- **Audit:** 10 decisions by hand over 1 round(s), 0 rejected; the set was frozen after round 1.
- **Runs made from code at:** 45cabfc.

**Caveats**

- The numbers are small: one miss out of 18 golden invoices is already 6%. Results show direction, not precise rates.
- Silver invoices are clean renders whose content was written by a model (OpenAI gpt-6.2-sol); they may be easier than real invoices, so golden is reported separately. 19 of the 40 silver invoices share the invoice date 2026-07-22.
- The golden labels and the silver dev set were seen while building, so they are not fully blind.
- Yen amounts such as '¥30,600' are read as unclear by the pipeline (decision 20 flags any 1,234 pattern), so the JPY silver invoice is expected to go to review although it is correct.
- The 'alone' rows replay the reference run's own readings in single-reader mode: same readings, no second model.
