# InvoiceAI evaluation report

Split: **dev**. Setups: **reference, local**. Generated 2026-12-10 from `results/runs/` by `invoiceai-eval report`.

Rows: **<setup> (both models)** is a setup as built: two models read in parallel and are compared field by field (**reference** is Sonnet + Haiku, the pipeline as delivered). **<model> alone** replays that model's own readings from the same run in single-reader mode (same readings, no second model, no extra call). **<model> solo run** is a real run with that model alone (dev only, to measure speed). A field is right, wrong, or sent to a human (left empty on purpose; not counted as wrong). Golden values are the mean over its runs, with the min–max range when the runs differ.

## 1. Summary

### Silver dev: 10 invoices × 1 run

| Row | Approved but wrong | Recall | Precision | False alarms | Automation | F1 | Field precision | Field coverage | Field accuracy | Line-item F1 | $ / invoice | s / invoice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference (both models) | 0.0% | 100.0% | 100.0% | 0.0% | 60.0% | 100.0% | 100.0% | 99.1% | 99.1% | 100.0% | $0.0287 | 4.4 |
| claude-sonnet-5-5 alone | 0.0% | 100.0% | 100.0% | 0.0% | 60.0% | 100.0% | 100.0% | 99.1% | 99.1% | 100.0% | $0.0274 | 4.4 |
| claude-haiku-5-5 alone | 0.0% | 100.0% | 100.0% | 0.0% | 60.0% | 100.0% | 100.0% | 99.1% | 99.1% | 100.0% | $0.0014 | 2.9 |
| local (both models) | 0.0% | 100.0% | 88.9% | 50.0% | 10.0% | 94.1% | 97.0% | 90.2% | 87.5% | 61.5% | $0.0000 | 84.4 |
| qwen2.5vl:7b alone | 83.3% | 44.4% | 100.0% | 0.0% | 60.0% | 61.5% | 95.5% | 99.1% | 94.6% | 96.2% | $0.0000 | 61.5 |
| gemma3:12b alone | 50.0% | 88.9% | 100.0% | 0.0% | 20.0% | 94.1% | 92.1% | 96.4% | 88.8% | 61.5% | $0.0000 | 61.0 |

Each model's own reading (component eval, all runs together):

| Model | Field accuracy | Line-item F1 |
| --- | --- | --- |
| claude-sonnet-5-5 | 99.6% | 100.0% |
| claude-haiku-5-5 | 99.6% | 100.0% |
| qwen2.5vl:7b | 94.6% | 96.2% |
| gemma3:12b | 88.8% | 61.5% |

## 2. Per-field accuracy

Share of fields right. '(both models)' is a setup's final output; the other columns are each model's own reading.

### Silver dev

| Field | reference (both models) | local (both models) | claude-sonnet-5-5 reading | claude-haiku-5-5 reading | qwen2.5vl:7b reading | gemma3:12b reading |
| --- | --- | --- | --- | --- | --- | --- |
| vendor_name | 100.0% | 90.0% | 100.0% | 100.0% | 100.0% | 90.0% |
| invoice_number | 90.0% | 90.0% | 100.0% | 100.0% | 90.0% | 90.0% |
| invoice_date | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| due_date | 100.0% | 90.0% | 100.0% | 100.0% | 90.0% | 100.0% |
| currency | 90.0% | 90.0% | 90.0% | 90.0% | 90.0% | 90.0% |
| subtotal | 100.0% | 90.0% | 100.0% | 100.0% | 100.0% | 90.0% |
| taxes.amount | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| taxes.label | 100.0% | 0.0% | 100.0% | 100.0% | 0.0% | 25.0% |
| taxes.rate | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| total | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| line_items.amount | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| line_items.description | 100.0% | 80.8% | 100.0% | 100.0% | 100.0% | 80.8% |
| line_items.item_code | 100.0% | 69.2% | 100.0% | 100.0% | 96.2% | 69.2% |
| line_items.quantity | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| line_items.unit_price | 100.0% | 92.3% | 100.0% | 100.0% | 100.0% | 92.3% |

## 3. Error list

Every wrong field, every invoice approved although it needed a human, and every false alarm.

### Silver dev

| Row | Run | Invoice | Field | Expected | Actual | Reason |
| --- | --- | --- | --- | --- | --- | --- |
| local (both models) | 1 | A01.pdf | taxes[0].label | HST | HST (13%) | no check flagged it |
| local (both models) | 1 | A04.png | taxes[0].label | MWST | MWST (8.1%) | no check flagged it |
| local (both models) | 1 | A12.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 1 | A12.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| local (both models) | 1 | A19.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| local (both models) | 1 | A24.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-08-19', gemma3:12b read missing. / qwen2.5vl:7b read '$1,512.50', gemma3:12b read '$1,112.50'. / qwen2.5vl:7b read 'Sales Tax (7.75%)', gemma3:12b read 'Sales Tax'. / qwen2.5vl:7b read 'missing', gemma3:12b read 'Cleaning of floor drain grates and catch baskets (per drain)'. / qwen2.5vl:7b read 'Cleaning of floor drain grates and catch baskets (per drain)', gemma3:12b read missing. |
| local (both models) | 1 | B09.pdf | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A01.pdf | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A01.pdf | taxes[0].label | HST | HST (13%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A04.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A04.png | taxes[0].label | MWST | MWST (8.1%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A12.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A12.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A12.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A19.pdf | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A19.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A24.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A24.png | due_date | missing | 2026-08-19 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A24.png | taxes[0].label | Sales Tax | Sales Tax (7.75%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A24.png | line_items[2].item_code | missing | missing | no check flagged it |
| qwen2.5vl:7b alone | 1 | B09.pdf | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | B14.png | taxes[0].label | Umsatzsteuer | Umsatzsteuer (19%) | no check flagged it |
| gemma3:12b alone | 1 | A01.pdf | taxes[0].label | HST | HST (13%) | no check flagged it |
| gemma3:12b alone | 1 | A01.pdf | line_items[0].description | 4 × 6 in. full-colour postcards, matte cardstock | 4 x 6 in. full-colour postcards, matte cardstock | no check flagged it |
| gemma3:12b alone | 1 | A01.pdf | line_items[0].unit_price | 0.84 | 0.8 | no check flagged it |
| gemma3:12b alone | 1 | A04.png | taxes[0].label | MWST | MWST (8.1%) | no check flagged it |
| gemma3:12b alone | 1 | A04.png | line_items[1].description | Entfettung der Maschinenverkleidungen (Stunden) | Entiftung der Maschinenverkleidungen (Stunden) | no check flagged it |
| gemma3:12b alone | 1 | A04.png | line_items[2].description | Anfahrtspauschale | Anfahrtsauschale | no check flagged it |
| gemma3:12b alone | 1 | A12.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 1 | A12.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| gemma3:12b alone | 1 | A19.pdf | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | A19.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | A19.pdf | line_items[2].item_code | missing | 90 mm borosilicate watch glass | no check flagged it |
| gemma3:12b alone | 1 | A24.png | subtotal | 1512.50 | 1112.50 | Line amounts add up to 1,512.50, but the subtotal is 1,112.50. |
| gemma3:12b alone | 1 | A24.png | line_items[2].item_code | missing | Cleaning of floor drain grates and catch baskets (per drain) | no check flagged it |
| gemma3:12b alone | 1 | A24.png | line_items[2].description | Cleaning of floor drain grates and catch baskets (per drain) | missing | no check flagged it |
| gemma3:12b alone | 1 | B01.pdf | vendor_name | Brackenfold Architecture Studio | Brakenfold Architecture Studio | no check flagged it |
| gemma3:12b alone | 1 | B09.pdf | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | B14.png | line_items[2].item_code | missing | Uhrglas, Durchmesser 90 mm | no check flagged it |
| gemma3:12b alone | 1 | B14.png | line_items[2].unit_price | 3.26 | 3.25 | no check flagged it |

## 4. Dataset notes

- **Golden:** 18 invoices: 3 real samples, 12 damaged copies (blur, tilt, noise, low resolution), 3 broken copies (one printed number changed). Keys written by hand.
- **Silver:** 40 generated invoices (25 tricky but correct, 15 with one planted mistake; B07 re-labelled correct by decision 43), split 10 dev / 30 test. Keys exact by construction.
- **Generation:** 41 calls to gpt-6.2-sol for 40 specs, 1 regenerated after failing validation (A15), $0.26.
- **Audit:** 10 decisions by hand over 1 round(s), 0 rejected; the set was frozen after round 1.
- **Runs made from code at:** 169fe6f, 45cabfc.

**Caveats**

- The numbers are small: one miss out of 18 golden invoices is already 6%. Results show direction, not precise rates.
- Silver invoices are clean renders whose content was written by a model (OpenAI gpt-6.2-sol); they may be easier than real invoices, so golden is reported separately. 19 of the 40 silver invoices share the invoice date 2026-07-22.
- The golden labels and the silver dev set were seen while building, so they are not fully blind.
- Decision 43 (one mark before three digits means thousands) was made after the first test run: silver A05 and B07 were rerun with it, and B07, planted to test the old rule, is expected approved since then.
- The 'alone' rows replay a two-model run's own readings in single-reader mode: same readings, no second model.
- Local models share one GPU: in a two-model local run each reading is slowed by the other, so the 'alone' latency of local models is too high. The solo runs on silver dev measure their real speed.
