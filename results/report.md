# InvoiceAI evaluation report

Split: **test**. Setups: **reference, local**. Generated 2026-12-11 from `results/runs/` by `invoiceai-eval report`.

Rows: **<setup> (both models)** is a setup as built: two models read in parallel and are compared field by field (**reference** is Sonnet + Haiku, the pipeline as delivered). **<model> alone** replays that model's own readings from the same run in single-reader mode (same readings, no second model, no extra call). **<model> solo run** is a real run with that model alone (dev only, to measure speed). A field is right, wrong, or sent to a human (left empty on purpose; not counted as wrong). Golden values are the mean over its runs, with the min–max range when the runs differ.

## 1. Summary

### Golden (real invoices): 18 invoices × 3 runs

| Row | Approved but wrong | Recall | Precision | False alarms | Automation | F1 | Field precision | Field coverage | Field accuracy | Line-item F1 | $ / invoice | s / invoice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference (both models) | 0.0% | 100.0% | 100.0% | 0.0% | 83.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | $0.0272 ($0.0272–$0.0272) | 4.3 (4.3–4.4) |
| claude-sonnet-5-5 alone | 0.0% | 100.0% | 100.0% | 0.0% | 83.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | $0.0259 ($0.0259–$0.0259) | 4.2 (4.2–4.3) |
| claude-haiku-5-5 alone | 0.0% | 100.0% | 100.0% | 0.0% | 83.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | $0.0013 ($0.0013–$0.0013) | 2.9 (2.8–3.0) |
| local (both models) | 100.0% | 70.0% | 46.7% | 100.0% | 16.7% | 56.0% | 97.5% | 93.9% | 91.5% | 91.7% | $0.0000 | 77.0 (75.8–77.9) |
| qwen2.5vl:7b alone | 60.0% | 25.0% | 100.0% | 0.0% | 83.3% | 40.0% | 95.5% | 100.0% | 95.5% | 100.0% | $0.0000 | 54.5 (53.7–55.1) |
| gemma3:12b alone | 85.7% | 25.0% | 100.0% | 0.0% | 77.8% | 40.0% | 93.1% | 99.2% | 92.3% | 91.7% | $0.0000 | 54.6 (53.7–55.1) |

Each model's own reading (component eval, all runs together):

| Model | Field accuracy | Line-item F1 |
| --- | --- | --- |
| claude-sonnet-5-5 | 100.0% | 100.0% |
| claude-haiku-5-5 | 100.0% | 100.0% |
| qwen2.5vl:7b | 95.5% | 100.0% |
| gemma3:12b | 92.3% | 91.7% |

### Silver test: 30 invoices × 1 run

| Row | Approved but wrong | Recall | Precision | False alarms | Automation | F1 | Field precision | Field coverage | Field accuracy | Line-item F1 | $ / invoice | s / invoice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference (both models) | 0.0% | 100.0% | 100.0% | 0.0% | 66.7% | 100.0% | 100.0% | 99.7% | 99.7% | 100.0% | $0.0311 | 5.4 |
| claude-sonnet-5-5 alone | 0.0% | 100.0% | 100.0% | 0.0% | 66.7% | 100.0% | 100.0% | 99.7% | 99.7% | 100.0% | $0.0295 | 5.3 |
| claude-haiku-5-5 alone | 0.0% | 100.0% | 100.0% | 0.0% | 66.7% | 100.0% | 100.0% | 99.7% | 99.7% | 100.0% | $0.0015 | 3.6 |
| local (both models) | 50.0% | 90.0% | 69.2% | 80.0% | 13.3% | 78.3% | 97.1% | 88.6% | 86.0% | 65.1% | $0.0000 | 109.7 |
| qwen2.5vl:7b alone | 61.1% | 50.0% | 91.7% | 12.5% | 60.0% | 64.7% | 91.6% | 81.8% | 75.0% | 71.1% | $0.0000 | 67.8 |
| gemma3:12b alone | 71.4% | 79.2% | 82.6% | 66.7% | 23.3% | 80.9% | 94.0% | 97.5% | 91.6% | 71.6% | $0.0000 | 79.0 |

Each model's own reading (component eval, all runs together):

| Model | Field accuracy | Line-item F1 |
| --- | --- | --- |
| claude-sonnet-5-5 | 99.9% | 100.0% |
| claude-haiku-5-5 | 99.9% | 100.0% |
| qwen2.5vl:7b | 75.1% | 71.1% |
| gemma3:12b | 91.6% | 71.6% |

## 2. Per-field accuracy

Share of fields right. '(both models)' is a setup's final output; the other columns are each model's own reading.

### Golden (real invoices)

| Field | reference (both models) | local (both models) | claude-sonnet-5-5 reading | claude-haiku-5-5 reading | qwen2.5vl:7b reading | gemma3:12b reading |
| --- | --- | --- | --- | --- | --- | --- |
| vendor_name | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| invoice_number | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| invoice_date | 100.0% | 72.2% | 100.0% | 100.0% | 100.0% | 72.2% |
| due_date | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| currency | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| subtotal | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| taxes.amount | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| taxes.label | 100.0% | 0.0% | 100.0% | 100.0% | 29.2% | 12.5% |
| taxes.rate | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| total | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| line_items.amount | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| line_items.description | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| line_items.item_code | 100.0% | 91.7% | 100.0% | 100.0% | 100.0% | 91.7% |
| line_items.quantity | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| line_items.unit_price | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

### Silver test

| Field | reference (both models) | local (both models) | claude-sonnet-5-5 reading | claude-haiku-5-5 reading | qwen2.5vl:7b reading | gemma3:12b reading |
| --- | --- | --- | --- | --- | --- | --- |
| vendor_name | 96.7% | 90.0% | 100.0% | 100.0% | 93.3% | 90.0% |
| invoice_number | 96.7% | 90.0% | 100.0% | 100.0% | 96.7% | 90.0% |
| invoice_date | 96.7% | 86.7% | 96.7% | 96.7% | 93.3% | 86.7% |
| due_date | 100.0% | 93.3% | 100.0% | 100.0% | 93.3% | 96.7% |
| currency | 100.0% | 100.0% | 100.0% | 100.0% | 96.7% | 100.0% |
| subtotal | 100.0% | 93.3% | 100.0% | 100.0% | 96.7% | 93.3% |
| taxes.amount | 100.0% | 100.0% | 100.0% | 100.0% | 93.8% | 100.0% |
| taxes.label | 100.0% | 0.0% | 100.0% | 100.0% | 6.2% | 18.8% |
| taxes.rate | 100.0% | 100.0% | 100.0% | 100.0% | 93.8% | 100.0% |
| total | 100.0% | 100.0% | 100.0% | 100.0% | 96.7% | 100.0% |
| line_items.amount | 100.0% | 88.4% | 100.0% | 100.0% | 70.5% | 96.1% |
| line_items.description | 100.0% | 86.0% | 100.0% | 100.0% | 69.8% | 93.0% |
| line_items.item_code | 100.0% | 72.9% | 100.0% | 100.0% | 65.1% | 78.3% |
| line_items.quantity | 100.0% | 90.7% | 100.0% | 100.0% | 70.5% | 99.2% |
| line_items.unit_price | 100.0% | 87.6% | 100.0% | 100.0% | 70.5% | 94.6% |

## 3. Error list

Every wrong field, every invoice approved although it needed a human, and every false alarm.

### Golden (real invoices)

| Row | Run | Invoice | Field | Expected | Actual | Reason |
| --- | --- | --- | --- | --- | --- | --- |
| local (both models) | 1 | 01_maple_tech_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 1 | 01_maple_tech_invoice_sample__blur.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 1 | 01_maple_tech_invoice_sample__blur.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| local (both models) | 1 | 02_atlas_office_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 1 | 02_atlas_office_invoice_sample__noise.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| local (both models) | 1 | 02_atlas_office_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 1 | 02_atlas_office_invoice_sample__tilt.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| local (both models) | 1 | 01_maple_tech_invoice_sample.pdf | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 1 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 1 | 01_maple_tech_invoice_sample__noise.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 1 | 01_maple_tech_invoice_sample__tampered.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 1 | 01_maple_tech_invoice_sample__tilt.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 1 | 02_atlas_office_invoice_sample.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'Sales tax (8.25%)', gemma3:12b read 'Sales tax'. |
| local (both models) | 1 | 02_atlas_office_invoice_sample__blur.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'Sales tax (8.25%)', gemma3:12b read 'Sales tax'. |
| local (both models) | 1 | 02_atlas_office_invoice_sample__lowres.jpg | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'Sales tax', gemma3:12b read 'Sales tax (8.25%)'. |
| local (both models) | 1 | 04_nordlicht_labs_invoice_sample.pdf | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2020-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 1 | 04_nordlicht_labs_invoice_sample__blur.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2023-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 1 | 04_nordlicht_labs_invoice_sample__lowres.jpg | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2023-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 1 | 04_nordlicht_labs_invoice_sample__noise.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2023-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 1 | 04_nordlicht_labs_invoice_sample__tilt.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 2 | 01_maple_tech_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 2 | 01_maple_tech_invoice_sample__blur.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 2 | 01_maple_tech_invoice_sample__blur.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| local (both models) | 2 | 02_atlas_office_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 2 | 02_atlas_office_invoice_sample__noise.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| local (both models) | 2 | 02_atlas_office_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 2 | 02_atlas_office_invoice_sample__tilt.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| local (both models) | 2 | 01_maple_tech_invoice_sample.pdf | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 2 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 2 | 01_maple_tech_invoice_sample__noise.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 2 | 01_maple_tech_invoice_sample__tampered.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 2 | 01_maple_tech_invoice_sample__tilt.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 2 | 02_atlas_office_invoice_sample.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'Sales tax (8.25%)', gemma3:12b read 'Sales tax'. |
| local (both models) | 2 | 02_atlas_office_invoice_sample__blur.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'Sales tax (8.25%)', gemma3:12b read 'Sales tax'. |
| local (both models) | 2 | 02_atlas_office_invoice_sample__lowres.jpg | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'Sales tax', gemma3:12b read 'Sales tax (8.25%)'. |
| local (both models) | 2 | 04_nordlicht_labs_invoice_sample.pdf | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2020-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 2 | 04_nordlicht_labs_invoice_sample__blur.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2023-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 2 | 04_nordlicht_labs_invoice_sample__lowres.jpg | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2023-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 2 | 04_nordlicht_labs_invoice_sample__noise.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2023-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 2 | 04_nordlicht_labs_invoice_sample__tilt.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 3 | 01_maple_tech_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 3 | 01_maple_tech_invoice_sample__blur.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 3 | 01_maple_tech_invoice_sample__blur.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| local (both models) | 3 | 02_atlas_office_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 3 | 02_atlas_office_invoice_sample__noise.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| local (both models) | 3 | 02_atlas_office_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 3 | 02_atlas_office_invoice_sample__tilt.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| local (both models) | 3 | 01_maple_tech_invoice_sample.pdf | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 3 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 3 | 01_maple_tech_invoice_sample__noise.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 3 | 01_maple_tech_invoice_sample__tampered.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 3 | 01_maple_tech_invoice_sample__tilt.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| local (both models) | 3 | 02_atlas_office_invoice_sample.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'Sales tax (8.25%)', gemma3:12b read 'Sales tax'. |
| local (both models) | 3 | 02_atlas_office_invoice_sample__blur.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'Sales tax (8.25%)', gemma3:12b read 'Sales tax'. |
| local (both models) | 3 | 02_atlas_office_invoice_sample__lowres.jpg | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'Sales tax', gemma3:12b read 'Sales tax (8.25%)'. |
| local (both models) | 3 | 04_nordlicht_labs_invoice_sample.pdf | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2020-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 3 | 04_nordlicht_labs_invoice_sample__blur.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2023-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 3 | 04_nordlicht_labs_invoice_sample__lowres.jpg | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2023-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 3 | 04_nordlicht_labs_invoice_sample__noise.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '2026-07-30', gemma3:12b read '2023-07-30'. / qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| local (both models) | 3 | 04_nordlicht_labs_invoice_sample__tilt.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__blur.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__blur.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 02_atlas_office_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | 02_atlas_office_invoice_sample__noise.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 02_atlas_office_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | 02_atlas_office_invoice_sample__tilt.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample.pdf | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample.pdf | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample.pdf | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__noise.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__noise.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__tampered.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__tampered.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__tilt.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 01_maple_tech_invoice_sample__tilt.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 02_atlas_office_invoice_sample.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | 02_atlas_office_invoice_sample.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 02_atlas_office_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | 02_atlas_office_invoice_sample__blur.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | 02_atlas_office_invoice_sample__tampered.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__blur.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__blur.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 02_atlas_office_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 2 | 02_atlas_office_invoice_sample__noise.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 02_atlas_office_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 2 | 02_atlas_office_invoice_sample__tilt.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample.pdf | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample.pdf | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample.pdf | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__noise.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__noise.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__tampered.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__tampered.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__tilt.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 01_maple_tech_invoice_sample__tilt.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 02_atlas_office_invoice_sample.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 2 | 02_atlas_office_invoice_sample.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 02_atlas_office_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 2 | 02_atlas_office_invoice_sample__blur.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 2 | 02_atlas_office_invoice_sample__tampered.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__blur.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__blur.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 02_atlas_office_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 3 | 02_atlas_office_invoice_sample__noise.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 02_atlas_office_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 3 | 02_atlas_office_invoice_sample__tilt.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample.pdf | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample.pdf | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample.pdf | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__noise.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__noise.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__tampered.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__tampered.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__tilt.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 01_maple_tech_invoice_sample__tilt.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 02_atlas_office_invoice_sample.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 3 | 02_atlas_office_invoice_sample.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 02_atlas_office_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 3 | 02_atlas_office_invoice_sample__blur.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 3 | 02_atlas_office_invoice_sample__tampered.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__blur.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__blur.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| gemma3:12b alone | 1 | 02_atlas_office_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 02_atlas_office_invoice_sample__noise.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | 02_atlas_office_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 02_atlas_office_invoice_sample__tilt.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample.pdf | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample.pdf | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample.pdf | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__noise.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__noise.png | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__tampered.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__tampered.png | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__tilt.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 1 | 01_maple_tech_invoice_sample__tilt.png | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 1 | 02_atlas_office_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 02_atlas_office_invoice_sample__lowres.jpg | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample.pdf | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample.pdf | invoice_date | 2026-07-30 | 2020-07-30 | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample.pdf | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__blur.png | invoice_date | 2026-07-30 | 2023-07-30 | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__blur.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__lowres.jpg | invoice_date | 2026-07-30 | 2023-07-30 | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__lowres.jpg | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__noise.png | invoice_date | 2026-07-30 | 2023-07-30 | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__noise.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__tampered.png | invoice_date | 2026-07-30 | 2020-07-30 | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__tampered.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | 04_nordlicht_labs_invoice_sample__tilt.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__blur.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__blur.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| gemma3:12b alone | 2 | 02_atlas_office_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 02_atlas_office_invoice_sample__noise.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 2 | 02_atlas_office_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 02_atlas_office_invoice_sample__tilt.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample.pdf | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample.pdf | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample.pdf | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__noise.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__noise.png | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__tampered.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__tampered.png | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__tilt.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 2 | 01_maple_tech_invoice_sample__tilt.png | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 2 | 02_atlas_office_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 02_atlas_office_invoice_sample__lowres.jpg | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample.pdf | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample.pdf | invoice_date | 2026-07-30 | 2020-07-30 | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample.pdf | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__blur.png | invoice_date | 2026-07-30 | 2023-07-30 | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__blur.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__lowres.jpg | invoice_date | 2026-07-30 | 2023-07-30 | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__lowres.jpg | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__noise.png | invoice_date | 2026-07-30 | 2023-07-30 | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__noise.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__tampered.png | invoice_date | 2026-07-30 | 2020-07-30 | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__tampered.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 2 | 04_nordlicht_labs_invoice_sample__tilt.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__blur.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__blur.png | taxes[1].label | QST | QST (9.975%) | no check flagged it |
| gemma3:12b alone | 3 | 02_atlas_office_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 02_atlas_office_invoice_sample__noise.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 3 | 02_atlas_office_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 02_atlas_office_invoice_sample__tilt.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample.pdf | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample.pdf | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample.pdf | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__lowres.jpg | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__noise.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__noise.png | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__tampered.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__tampered.png | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__tilt.png | taxes[0].label | GST | GST (5%) | no check flagged it |
| gemma3:12b alone | 3 | 01_maple_tech_invoice_sample__tilt.png | taxes[1].label | QST | GST (9.975%) | no check flagged it |
| gemma3:12b alone | 3 | 02_atlas_office_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 02_atlas_office_invoice_sample__lowres.jpg | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample.pdf | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample.pdf | invoice_date | 2026-07-30 | 2020-07-30 | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample.pdf | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__blur.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__blur.png | invoice_date | 2026-07-30 | 2023-07-30 | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__blur.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__lowres.jpg | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__lowres.jpg | invoice_date | 2026-07-30 | 2023-07-30 | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__lowres.jpg | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__noise.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__noise.png | invoice_date | 2026-07-30 | 2023-07-30 | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__noise.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__tampered.png | invoice_date | 2026-07-30 | 2020-07-30 | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__tampered.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__tilt.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 3 | 04_nordlicht_labs_invoice_sample__tilt.png | taxes[0].label | VAT | VAT (20%) | no check flagged it |

### Silver test

| Row | Run | Invoice | Field | Expected | Actual | Reason |
| --- | --- | --- | --- | --- | --- | --- |
| local (both models) | 1 | A20.png | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 1 | A20.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| local (both models) | 1 | A21.pdf | (invoice) | approved | approved | approved but needed a human |
| local (both models) | 1 | A21.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| local (both models) | 1 | A02.png | taxes[0].label | TVA | TVA (20%) | no check flagged it |
| local (both models) | 1 | A03.pdf | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'VAT', gemma3:12b read 'VAT (20%)'. / qwen2.5vl:7b read '£4.75', gemma3:12b read '£24.75'. |
| local (both models) | 1 | A05.pdf | taxes[0].label | Consumption tax | Consumption tax (10%) | no check flagged it |
| local (both models) | 1 | A06.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'MwSt. (19%)', gemma3:12b read 'MwSt.'. / qwen2.5vl:7b read 'Bestandsaufnahme und digitale Grundrisszeichnung für den Büroausbau', gemma3:12b read 'Bestandsaufnahme und digitale Grundrissezeichnung für den Bürausbau'. / qwen2.5vl:7b read 'Entwurfsvarianten für die neue Büroaufteilung Material- und Farbkonzept für Empfang und Besprechungsräume', gemma3:12b read 'Entwurfsvarianten für die neue Büroraumteilung'. / qwen2.5vl:7b read missing, gemma3:12b read 'Material- und Farbkonzept für Empfang und Besprechungsräume'. / qwen2.5vl:7b read 'Material- und Farbkonzept für Empfang und Besprechungsräume', gemma3:12b read unreadable. |
| local (both models) | 1 | A07.pdf | taxes[0].label | TVA | TVA (20%) | no check flagged it |
| local (both models) | 1 | A08.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read '$1,450,149.66', gemma3:12b read '$1,450.149.66'. |
| local (both models) | 1 | A09.pdf | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read missing, gemma3:12b read unreadable. |
| local (both models) | 1 | A10.png | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| local (both models) | 1 | A11.pdf | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 4 rows, gemma3:12b read 3 rows. |
| local (both models) | 1 | A13.pdf | line_items[1].item_code | missing | PL-115 | no check flagged it |
| local (both models) | 1 | A14.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read missing, gemma3:12b read unreadable. |
| local (both models) | 1 | A17.pdf | line_items[13].item_code | missing | LS-113 | no check flagged it |
| local (both models) | 1 | A18.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'BR-205', gemma3:12b read 'Charging system diagnostic labor for fleet van 22 (hrs)'. / qwen2.5vl:7b read 'Rear brake service labor for fleet van 14 (hrs)', gemma3:12b read unreadable. / qwen2.5vl:7b read '3.5 hrs', gemma3:12b read '2 hrs'. / qwen2.5vl:7b read '$108.00', gemma3:12b read '$95.00'. / qwen2.5vl:7b read '$378.00', gemma3:12b read '$190.00'. / qwen2.5vl:7b read 'Charging system diagnostic labor for fleet van 22 (hrs)', gemma3:12b read 'Rear brake service labor for fleet van 14 (hrs)'. / qwen2.5vl:7b read '2 hrs', gemma3:12b read '3.5 hrs'. / qwen2.5vl:7b read '$95.00', gemma3:12b read '$108.00'. / qwen2.5vl:7b read '$190.00', gemma3:12b read '$378.00'. |
| local (both models) | 1 | A22.png | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b read 'IT-245', gemma3:12b read unreadable. |
| local (both models) | 1 | A23.pdf | invoice_date | 2026-09-23 | 2026-10-23 | no check flagged it |
| local (both models) | 1 | A23.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| local (both models) | 1 | A23.pdf | line_items[0].unit_price | 4.25 | 3.25 | no check flagged it |
| local (both models) | 1 | A23.pdf | line_items[17].unit_price | 1.25 | 1.75 | no check flagged it |
| local (both models) | 1 | A23.pdf | line_items[17].amount | 100.00 | 140.00 | no check flagged it |
| local (both models) | 1 | A23.pdf | line_items[18].description | Stainless steel flatware set rental | Stainless steel flatware rental | no check flagged it |
| local (both models) | 1 | A23.pdf | line_items[19].description | Water goblet rental | Glass goblet rental | no check flagged it |
| local (both models) | 1 | A23.pdf | line_items[19].unit_price | 0.85 | 1.00 | no check flagged it |
| local (both models) | 1 | A23.pdf | line_items[19].amount | 68.00 | 80.00 | no check flagged it |
| local (both models) | 1 | A25.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| local (both models) | 1 | B03.pdf | taxes[0].label | Sales tax | Sales tax (7.5%) | no check flagged it |
| local (both models) | 1 | B10.png | vendor_name | missing | 4827 Indigo Hem Drive Suite 204 Austin, TX 78758 | no check flagged it |
| local (both models) | 1 | B10.png | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| local (both models) | 1 | B13.pdf | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| local (both models) | 1 | B15.pdf | taxes[0].label | HST (Ontario) | HST (Ontario) (13%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A20.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A20.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A21.pdf | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A21.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A02.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A02.png | taxes[0].label | TVA | TVA (20%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A05.pdf | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A05.pdf | taxes[0].label | Consumption tax | Consumption tax (10%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A06.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A06.png | taxes[0].label | MwSt. | MwSt. (19%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A06.png | line_items[1].description | Entwurfsvarianten für die neue Büroaufteilung | Entwurfsvarianten für die neue Büroaufteilung Material- und Farbkonzept für Empfang und Besprechungsräume | no check flagged it |
| qwen2.5vl:7b alone | 1 | A07.pdf | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A07.pdf | taxes[0].label | TVA | TVA (20%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A10.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A10.png | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A13.pdf | taxes[0].label | Sales Tax (Exempt) | Sales Tax (Exempt) (0%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A13.pdf | line_items[1].item_code | missing | PL-115 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A13.pdf | line_items[1].description | Planting bed cleanup and edging, labor hour | Native sedge plug, installed | no check flagged it |
| qwen2.5vl:7b alone | 1 | A13.pdf | line_items[1].quantity | 6 | 18 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A13.pdf | line_items[1].unit_price | 62.50 | 14.25 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A13.pdf | line_items[1].amount | 375.00 | 256.50 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A13.pdf | line_items[2].description | Native sedge plug, installed | Planting bed cleanup and edging, labor hour | no check flagged it |
| qwen2.5vl:7b alone | 1 | A13.pdf | line_items[2].quantity | 18 | 6 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A13.pdf | line_items[2].unit_price | 14.25 | 62.50 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A13.pdf | line_items[2].amount | 256.50 | 375.00 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A17.pdf | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A17.pdf | line_items[2].item_code | missing | LS-102 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A17.pdf | line_items[4].item_code | missing | LS-104 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A17.pdf | line_items[7].item_code | missing | LS-107 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A17.pdf | line_items[9].item_code | missing | LS-109 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A17.pdf | line_items[11].item_code | missing | LS-111 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A17.pdf | line_items[13].item_code | missing | LS-113 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A17.pdf | line_items[15].item_code | missing | DC-201 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A18.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A18.png | line_items[1].item_code | missing | BR-205 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A18.png | line_items[1].description | Charging system diagnostic labor for fleet van 22 (hrs) | Rear brake service labor for fleet van 14 (hrs) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A18.png | line_items[1].quantity | 2 | 3.5 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A18.png | line_items[1].unit_price | 95.00 | 108.00 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A18.png | line_items[1].amount | 190.00 | 378.00 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A18.png | line_items[2].description | Rear brake service labor for fleet van 14 (hrs) | Charging system diagnostic labor for fleet van 22 (hrs) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A18.png | line_items[2].quantity | 3.5 | 2 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A18.png | line_items[2].unit_price | 108.00 | 95.00 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A18.png | line_items[2].amount | 378.00 | 190.00 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A22.png | (invoice) | approved | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | A22.png | line_items[2].item_code | missing | IT-245 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A23.pdf | (invoice) | approved | needs_review | false alarm: qwen2.5vl:7b failed: Ollama did not answer within 300 seconds. |
| qwen2.5vl:7b alone | 1 | A25.pdf | due_date | missing | 2026-08-17 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A25.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | A25.pdf | line_items[1].item_code | missing | EP-250 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A25.pdf | line_items[1].description | Cohesive veterinary bandage, 2 in, pack of 4 rolls | Disposable absorbent exam table pads, case of 50 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A25.pdf | line_items[1].quantity | 6 | 2 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A25.pdf | line_items[1].unit_price | 8.40 | 35.20 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A25.pdf | line_items[1].amount | 50.40 | 70.40 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A25.pdf | line_items[2].description | Disposable absorbent exam table pads, case of 50 | Cohesive veterinary bandage, 2 in, pack of 4 rolls | no check flagged it |
| qwen2.5vl:7b alone | 1 | A25.pdf | line_items[2].quantity | 2 | 6 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A25.pdf | line_items[2].unit_price | 35.20 | 8.40 | no check flagged it |
| qwen2.5vl:7b alone | 1 | A25.pdf | line_items[2].amount | 70.40 | 50.40 | no check flagged it |
| qwen2.5vl:7b alone | 1 | B02.png | taxes[0].label | Sales tax | Sales tax (7.5%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | B03.pdf | taxes[0].label | Sales tax | Sales tax (7.5%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | B08.png | line_items[1].item_code | missing | CL-125 | no check flagged it |
| qwen2.5vl:7b alone | 1 | B08.png | line_items[1].description | Shrub pruning and shaping (per crew hour) | Landscape bed cleanup and green waste hauling | no check flagged it |
| qwen2.5vl:7b alone | 1 | B08.png | line_items[1].quantity | 4 | 1 | no check flagged it |
| qwen2.5vl:7b alone | 1 | B08.png | line_items[1].unit_price | 72.50 | 175.00 | no check flagged it |
| qwen2.5vl:7b alone | 1 | B08.png | line_items[1].amount | 290.00 | 175.00 | no check flagged it |
| qwen2.5vl:7b alone | 1 | B08.png | line_items[2].description | Landscape bed cleanup and green waste hauling | Shrub pruning and shaping (per crew hour) | no check flagged it |
| qwen2.5vl:7b alone | 1 | B08.png | line_items[2].quantity | 1 | 4 | no check flagged it |
| qwen2.5vl:7b alone | 1 | B08.png | line_items[2].unit_price | 175.00 | 72.50 | no check flagged it |
| qwen2.5vl:7b alone | 1 | B08.png | line_items[2].amount | 175.00 | 290.00 | no check flagged it |
| qwen2.5vl:7b alone | 1 | B10.png | (invoice) | needs_review | approved | approved but needed a human |
| qwen2.5vl:7b alone | 1 | B10.png | vendor_name | missing | 4827 Indigo Hem Drive Suite 204 Austin, TX 78758 | no check flagged it |
| qwen2.5vl:7b alone | 1 | B10.png | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | B13.pdf | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | B15.pdf | taxes[0].label | HST (Ontario) | HST (Ontario) (13%) | no check flagged it |
| qwen2.5vl:7b alone | 1 | B15.pdf | line_items[1].item_code | missing | UP-210 | no check flagged it |
| gemma3:12b alone | 1 | A20.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | A20.png | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | A21.pdf | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | A21.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | A02.png | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | A02.png | vendor_name | Nivrelis Conseil Informatique SARL | Nivreis Conseil Informatique SARL | no check flagged it |
| gemma3:12b alone | 1 | A02.png | taxes[0].label | TVA | TVA (20%) | no check flagged it |
| gemma3:12b alone | 1 | A03.pdf | taxes[0].label | VAT | VAT (20%) | no check flagged it |
| gemma3:12b alone | 1 | A03.pdf | line_items[1].unit_price | 4.75 | 24.75 | no check flagged it |
| gemma3:12b alone | 1 | A05.pdf | taxes[0].label | Consumption tax | Consumption tax (10%) | no check flagged it |
| gemma3:12b alone | 1 | A05.pdf | line_items[2].description | Stainless steel instrument trays, 240 × 180 mm | Stainless steel instrument trays, 240 x 180 mm | no check flagged it |
| gemma3:12b alone | 1 | A06.png | line_items[0].description | Bestandsaufnahme und digitale Grundrisszeichnung für den Büroausbau | Bestandsaufnahme und digitale Grundrissezeichnung für den Bürausbau | no check flagged it |
| gemma3:12b alone | 1 | A06.png | line_items[1].description | Entwurfsvarianten für die neue Büroaufteilung | Entwurfsvarianten für die neue Büroraumteilung | no check flagged it |
| gemma3:12b alone | 1 | A06.png | line_items[2].item_code | missing | Material- und Farbkonzept für Empfang und Besprechungsräume | no check flagged it |
| gemma3:12b alone | 1 | A07.pdf | invoice_number | HVS-2026-047 | HVS-2020-047 | no check flagged it |
| gemma3:12b alone | 1 | A07.pdf | invoice_date | 2026-07-22 | 2020-07-22 | no check flagged it |
| gemma3:12b alone | 1 | A07.pdf | due_date | 2026-08-21 | 2020-08-21 | no check flagged it |
| gemma3:12b alone | 1 | A07.pdf | taxes[0].label | TVA | TVA (20%) | no check flagged it |
| gemma3:12b alone | 1 | A08.png | (invoice) | approved | needs_review | false alarm: '$1,450.149.66' could not be read as a number. Check the invoice and type it. |
| gemma3:12b alone | 1 | A09.pdf | (invoice) | approved | needs_review | false alarm: Marked unreadable: it is on the invoice but could not be read. |
| gemma3:12b alone | 1 | A10.png | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[0].unit_price | 212.50 | 12.50 | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[1].item_code | missing | FSC-01 | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[2].item_code | FSC-01 | missing | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[2].description | Fuel surcharge | Destination liftgate delivery | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[2].unit_price | 83.00 | 142.50 | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[2].amount | 83.00 | 142.50 | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[3].item_code | missing | no such row | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[3].description | Destination liftgate delivery | no such row | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[3].quantity | 1 | no such row | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[3].unit_price | 142.50 | no such row | no check flagged it |
| gemma3:12b alone | 1 | A11.pdf | line_items[3].amount | 142.50 | no such row | no check flagged it |
| gemma3:12b alone | 1 | A13.pdf | (invoice) | approved | approved | approved but needed a human |
| gemma3:12b alone | 1 | A13.pdf | line_items[1].item_code | missing | PL-115 | no check flagged it |
| gemma3:12b alone | 1 | A14.png | (invoice) | approved | needs_review | false alarm: Marked unreadable: it is on the invoice but could not be read. |
| gemma3:12b alone | 1 | A17.pdf | vendor_name | Alderquill Commercial Law PLLC | Alderqill Commercial Law PLLC | no check flagged it |
| gemma3:12b alone | 1 | A17.pdf | subtotal | 6286.00 | 52286.00 | Line amounts add up to 6,286.00, but the subtotal is 52,286.00. |
| gemma3:12b alone | 1 | A17.pdf | line_items[11].item_code | missing | LS-113 | no check flagged it |
| gemma3:12b alone | 1 | A17.pdf | line_items[13].item_code | missing | LS-113 | no check flagged it |
| gemma3:12b alone | 1 | A18.png | line_items[1].item_code | missing | Charging system diagnostic labor for fleet van 22 (hrs) | no check flagged it |
| gemma3:12b alone | 1 | A22.png | (invoice) | approved | needs_review | false alarm: Marked unreadable: it is on the invoice but could not be read. |
| gemma3:12b alone | 1 | A23.pdf | invoice_date | 2026-09-23 | 2026-10-23 | no check flagged it |
| gemma3:12b alone | 1 | A23.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | A23.pdf | line_items[0].unit_price | 4.25 | 3.25 | no check flagged it |
| gemma3:12b alone | 1 | A23.pdf | line_items[17].unit_price | 1.25 | 1.75 | no check flagged it |
| gemma3:12b alone | 1 | A23.pdf | line_items[17].amount | 100.00 | 140.00 | no check flagged it |
| gemma3:12b alone | 1 | A23.pdf | line_items[18].description | Stainless steel flatware set rental | Stainless steel flatware rental | no check flagged it |
| gemma3:12b alone | 1 | A23.pdf | line_items[19].description | Water goblet rental | Glass goblet rental | no check flagged it |
| gemma3:12b alone | 1 | A23.pdf | line_items[19].unit_price | 0.85 | 1.00 | no check flagged it |
| gemma3:12b alone | 1 | A23.pdf | line_items[19].amount | 68.00 | 80.00 | no check flagged it |
| gemma3:12b alone | 1 | A25.pdf | invoice_date | 2026-08-17 | 2016-08-17 | no check flagged it |
| gemma3:12b alone | 1 | A25.pdf | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | B02.png | line_items[2].amount | 510.00 | 10.00 | Quantity 12 x unit price 42.50 = 510.00, but the line amount is 10.00. |
| gemma3:12b alone | 1 | B03.pdf | taxes[0].label | Sales tax | Sales tax (7.5%) | no check flagged it |
| gemma3:12b alone | 1 | B10.png | vendor_name | missing | 4827 Indigo Hem Drive Suite 204 Austin, TX 78758 | no check flagged it |
| gemma3:12b alone | 1 | B10.png | taxes[0].label | Sales Tax | Sales Tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | B13.pdf | taxes[0].label | Sales tax | Sales tax (8.25%) | no check flagged it |
| gemma3:12b alone | 1 | B13.pdf | line_items[1].item_code | missing | BR-145 | no check flagged it |
| gemma3:12b alone | 1 | B15.pdf | (invoice) | needs_review | approved | approved but needed a human |
| gemma3:12b alone | 1 | B15.pdf | invoice_number | TFU-2026-087 | TFJ-2026-087 | no check flagged it |
| gemma3:12b alone | 1 | B15.pdf | taxes[0].label | HST (Ontario) | HST (Ontario) (13%) | no check flagged it |
| gemma3:12b alone | 1 | B15.pdf | line_items[1].item_code | missing | FM-045 | no check flagged it |

## 4. Dataset notes

- **Golden:** 18 invoices: 3 real samples, 12 damaged copies (blur, tilt, noise, low resolution), 3 broken copies (one printed number changed). Keys written by hand.
- **Silver:** 40 generated invoices (25 tricky but correct, 15 with one planted mistake; B07 re-labelled correct by decision 43), split 10 dev / 30 test. Keys exact by construction.
- **Generation:** 41 calls to gpt-6.2-sol for 40 specs, 1 regenerated after failing validation (A15), $0.26.
- **Audit:** 10 decisions by hand over 1 round(s), 0 rejected; the set was frozen after round 1.
- **Runs made from code at:** 40a6f73+changes, 5edfb76, 5edfb76+changes.

**Caveats**

- The numbers are small: one miss out of 18 golden invoices is already 6%. Results show direction, not precise rates.
- Silver invoices are clean renders whose content was written by a model (OpenAI gpt-6.2-sol); they may be easier than real invoices, so golden is reported separately. 19 of the 40 silver invoices share the invoice date 2026-07-22.
- The golden labels and the silver dev set were seen while building, so they are not fully blind.
- Decision 43 (one mark before three digits means thousands) was made after the first test run: silver A05 and B07 were rerun with it, and B07, planted to test the old rule, is expected approved since then.
- The 'alone' rows replay a two-model run's own readings in single-reader mode: same readings, no second model.
- Local models share one GPU: in a two-model local run each reading is slowed by the other, so the 'alone' latency of local models is too high. The solo runs on silver dev measure their real speed.
