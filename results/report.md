# InvoiceAI evaluation report

Split: **test**. Setups: **reference**. Generated 2026-12-10 from `results/runs/` by `invoiceai-eval report`.

Rows: **<setup> (both models)** is a setup as built: two models read in parallel and are compared field by field (**reference** is Sonnet + Haiku, the pipeline as delivered). **<model> alone** replays that model's own readings from the same run in single-reader mode (same readings, no second model, no extra call). **<model> solo run** is a real run with that model alone (dev only, to measure speed). A field is right, wrong, or sent to a human (left empty on purpose; not counted as wrong). Golden values are the mean over its runs, with the min–max range when the runs differ.

## 1. Summary

### Golden (real invoices): 18 invoices × 3 runs

| Row | Approved but wrong | Recall | Precision | False alarms | Automation | F1 | Field precision | Field coverage | Field accuracy | Line-item F1 | $ / invoice | s / invoice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference (both models) | 0.0% | 100.0% | 100.0% | 0.0% | 83.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | $0.0272 ($0.0272–$0.0272) | 4.3 (4.3–4.4) |
| claude-sonnet-5-5 alone | 0.0% | 100.0% | 100.0% | 0.0% | 83.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | $0.0259 ($0.0259–$0.0259) | 4.2 (4.2–4.3) |
| claude-haiku-5-5 alone | 0.0% | 100.0% | 100.0% | 0.0% | 83.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | $0.0013 ($0.0013–$0.0013) | 2.9 (2.8–3.0) |

Each model's own reading (component eval, all runs together):

| Model | Field accuracy | Line-item F1 |
| --- | --- | --- |
| claude-sonnet-5-5 | 100.0% | 100.0% |
| claude-haiku-5-5 | 100.0% | 100.0% |

### Silver test: 30 invoices × 1 run

| Row | Approved but wrong | Recall | Precision | False alarms | Automation | F1 | Field precision | Field coverage | Field accuracy | Line-item F1 | $ / invoice | s / invoice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference (both models) | 0.0% | 100.0% | 91.7% | 5.3% | 60.0% | 95.7% | 100.0% | 98.6% | 98.6% | 97.7% | $0.0311 | 5.2 |
| claude-sonnet-5-5 alone | 0.0% | 100.0% | 91.7% | 5.3% | 60.0% | 95.7% | 100.0% | 98.6% | 98.6% | 97.7% | $0.0295 | 5.2 |
| claude-haiku-5-5 alone | 0.0% | 100.0% | 91.7% | 5.3% | 60.0% | 95.7% | 100.0% | 98.6% | 98.6% | 97.7% | $0.0015 | 3.6 |

Each model's own reading (component eval, all runs together):

| Model | Field accuracy | Line-item F1 |
| --- | --- | --- |
| claude-sonnet-5-5 | 98.8% | 97.7% |
| claude-haiku-5-5 | 98.8% | 97.7% |

## 2. Per-field accuracy

Share of fields right. '(both models)' is a setup's final output; the other columns are each model's own reading.

### Golden (real invoices)

| Field | reference (both models) | claude-sonnet-5-5 reading | claude-haiku-5-5 reading |
| --- | --- | --- | --- |
| vendor_name | 100.0% | 100.0% | 100.0% |
| invoice_number | 100.0% | 100.0% | 100.0% |
| invoice_date | 100.0% | 100.0% | 100.0% |
| due_date | 100.0% | 100.0% | 100.0% |
| currency | 100.0% | 100.0% | 100.0% |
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

### Silver test

| Field | reference (both models) | claude-sonnet-5-5 reading | claude-haiku-5-5 reading |
| --- | --- | --- | --- |
| vendor_name | 96.7% | 100.0% | 100.0% |
| invoice_number | 96.7% | 100.0% | 100.0% |
| invoice_date | 96.7% | 96.7% | 96.7% |
| due_date | 100.0% | 100.0% | 100.0% |
| currency | 100.0% | 100.0% | 100.0% |
| subtotal | 93.3% | 93.3% | 93.3% |
| taxes.amount | 93.8% | 93.8% | 93.8% |
| taxes.label | 100.0% | 100.0% | 100.0% |
| taxes.rate | 100.0% | 100.0% | 100.0% |
| total | 96.7% | 96.7% | 96.7% |
| line_items.amount | 97.7% | 97.7% | 97.7% |
| line_items.description | 100.0% | 100.0% | 100.0% |
| line_items.item_code | 100.0% | 100.0% | 100.0% |
| line_items.quantity | 100.0% | 100.0% | 100.0% |
| line_items.unit_price | 97.7% | 97.7% | 97.7% |

## 3. Error list

Every wrong field, every invoice approved although it needed a human, and every false alarm.

### Golden (real invoices)

No errors.

### Silver test

| Row | Run | Invoice | Field | Expected | Actual | Reason |
| --- | --- | --- | --- | --- | --- | --- |
| reference (both models) | 1 | A05.pdf | (invoice) | approved | needs_review | false alarm: Could not convert '¥30,600' with certainty. / Could not convert '¥33,660' with certainty. / Could not convert '¥3,060' with certainty. / Could not convert '¥2,150' with certainty. / Could not convert '¥12,900' with certainty. / Could not convert '¥2,880' with certainty. / Could not convert '¥11,520' with certainty. / Could not convert '¥2,060' with certainty. / Could not convert '¥6,180' with certainty. |
| claude-sonnet-5-5 alone | 1 | A05.pdf | (invoice) | approved | needs_review | false alarm: Could not convert '¥30,600' with certainty. / Could not convert '¥33,660' with certainty. / Could not convert '¥3,060' with certainty. / Could not convert '¥2,150' with certainty. / Could not convert '¥12,900' with certainty. / Could not convert '¥2,880' with certainty. / Could not convert '¥11,520' with certainty. / Could not convert '¥2,060' with certainty. / Could not convert '¥6,180' with certainty. |
| claude-haiku-5-5 alone | 1 | A05.pdf | (invoice) | approved | needs_review | false alarm: Could not convert '¥30,600' with certainty. / Could not convert '¥33,660' with certainty. / Could not convert '¥3,060' with certainty. / Could not convert '¥2,150' with certainty. / Could not convert '¥12,900' with certainty. / Could not convert '¥2,880' with certainty. / Could not convert '¥11,520' with certainty. / Could not convert '¥2,060' with certainty. / Could not convert '¥6,180' with certainty. |

## 4. Dataset notes

- **Golden:** 18 invoices: 3 real samples, 12 damaged copies (blur, tilt, noise, low resolution), 3 broken copies (one printed number changed). Keys written by hand.
- **Silver:** 40 generated invoices (25 tricky but correct, 15 with one planted mistake), split 10 dev / 30 test. Keys exact by construction.
- **Generation:** 41 calls to gpt-6.2-sol for 40 specs, 1 regenerated after failing validation (A15), $0.26.
- **Audit:** 10 decisions by hand over 1 round(s), 0 rejected; the set was frozen after round 1.
- **Runs made from code at:** 5edfb76, 5edfb76+changes.

**Caveats**

- The numbers are small: one miss out of 18 golden invoices is already 6%. Results show direction, not precise rates.
- Silver invoices are clean renders whose content was written by a model (OpenAI gpt-6.2-sol); they may be easier than real invoices, so golden is reported separately. 19 of the 40 silver invoices share the invoice date 2026-07-22.
- The golden labels and the silver dev set were seen while building, so they are not fully blind.
- Yen amounts such as '¥30,600' are read as unclear by the pipeline (decision 20 flags any 1,234 pattern), so the JPY silver invoice is expected to go to review although it is correct.
- The 'alone' rows replay a two-model run's own readings in single-reader mode: same readings, no second model.
- Local models share one GPU: in a two-model local run each reading is slowed by the other, so the 'alone' latency of local models is too high. The solo runs on silver dev measure their real speed.
