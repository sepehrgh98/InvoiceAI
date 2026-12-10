# InvoiceAI: Phase 2 evaluation design

## Overview

Phase 2 measures how well InvoiceAI extracts invoice fields and how well it decides which invoices a human must check. The Phase 1 pipeline is the reference design. Alternative designs are scored on the same data and the same metrics, so the trade-off between accuracy, cost and latency is visible in one table.

Only extraction is evaluated with a dataset, because it is the only step that can be randomly wrong. Normalization, comparison, checks and the decision are deterministic and already covered by unit tests.

The evaluation has two levels:

- **Component eval:** each model on its own. Did it read each field right?
- **System eval:** the whole pipeline. Are the final values right, and did the invoice go to the right place (approved or needs review)?

Both levels come from one run per document. Each model's reading is already logged in `readings.jsonl`, so it is scored as the component result. The final output is scored as the system result.

## Metrics

The headline metric is the **approved-but-wrong rate**: of the invoices that went straight to approved, the share with at least one wrong value. This is the error finance pays for, and the target is zero.

### Field level: the extracted values

The system leaves a field empty when the models disagree or a value is ambiguous, so it does not always answer. Each field ends as **right**, **wrong** or **sent to human** (empty, not counted as wrong).

| Metric | Formula | Question it answers | Component | System |
| --- | --- | --- | --- | --- |
| Accuracy | right / all fields | How often is a single model right? | ✓ | |
| Field precision | right / fields filled in | When we give a value, how often is it right? | | ✓ |
| Field coverage | fields filled in / all fields | How much do we fill in without help? | | ✓ |
| Line-item precision, recall, F1 | over matched rows | Did we miss rows or invent extra ones? | ✓ | ✓ |

A single model always answers, so its precision equals its accuracy and its coverage is 100%.

### Document level: the review flag

The review flag is a yes/no classifier. **Positive** means the invoice needs a human: it is broken (case B), or at least one value in our output is wrong.

| Metric | Formula | Question it answers |
| --- | --- | --- |
| Recall (caught) | flagged positives / all positives | Of the invoices that needed a human, how many did we flag? |
| Precision | flagged positives / all flagged | Of the invoices we flagged, how many really needed a human? |
| False alarm rate | flagged negatives / all negatives | Of the clean invoices, how many did we flag for nothing? |
| Approved-but-wrong rate | positives approved / all approved | Of what we approved, how much was wrong? |
| Automation rate | approved / all invoices | How much work did we take off people? |
| F1 | 2 × precision × recall / (precision + recall) | Shown for reference only |

**Why F1 is not the headline.** F1 weighs a missed error and a false alarm equally. They are not equal: a missed error means wrong money is paid, while a false alarm costs a reviewer about 30 seconds. The report therefore leads with recall and the approved-but-wrong rate, and shows precision, false alarms and automation beside them.

### Cost and speed

| Metric | Unit | Component | System |
| --- | --- | --- | --- |
| Latency | seconds per invoice | ✓ | ✓ |
| Cost | US dollars per invoice | ✓ | ✓ |

Recall and automation pull against each other: sending everything to review gives 100% recall and 0% automation. Both are always reported together.

## Datasets

The evaluation uses 58 labelled invoices in two sets, reported separately: golden shows the system works on real invoices, and silver gives volume and variety.

| Set | Clean (should be approved) | Broken (should go to review) | Total |
| --- | --- | --- | --- |
| Golden | 3 real samples + 12 damaged copies | 3 edited copies | 18 |
| Silver | 25 | 15 | 40 |
| All | 40 | 18 | 58 |

**The one-line difference:** for golden, the invoice comes first and a human writes the answer; for silver, the answer comes first and code draws the invoice.

### Golden set (real invoices)

1. **Answer keys:** one JSON file per real sample, written by hand, holding the normalized value of every field.
2. **Damaged copies:** 4 kinds of damage per sample: blur, tilt, noise, and low resolution with JPEG artifacts. A damaged copy inherits its sample's answer key (3 × 4 = 12).
3. **Broken copies:** code covers one printed number (for example the total) with a white box and prints a different number on top. The planted change and the expected outcome (review) are recorded with the copy (3).

Golden is test only; it is too small to split.

### Silver set (generated invoices)

An LLM writes invoice specs and code renders them, so the spec is the exact answer key. Each spec also stores its case and its expected outcome.

**Case A: tricky but correct, expected approved (25)**

1. Currencies: USD, CAD, EUR, GBP, CHF, JPY (no cents).
2. Number formats: `1,234.56`, `1.234,56`, `1 234,56`.
3. Date formats: `2026-07-22`, `22.07.2026`, `July 22, 2026`, `22 Jul 2026`.
4. Taxes: two taxes, zero tax, no tax line.
5. Line items: none, one, a long table of 15+ rows, quantities with units such as `4 hrs`.
6. Label synonyms: "Bill No." for invoice number, "Amount Due" for total.
7. Layouts: different fonts, totals at the top, 2-page invoices.
8. No due date, or only "Net 30" printed (expected: missing).

**Case B: something is wrong, expected needs review (15)**

1. Bad math: line amount, subtotal, tax amount or total does not add up.
2. Unclear values: `03/04/2026`, a bare `$` with no currency code, `1,234`.
3. Missing required field: no invoice number or no vendor name.
4. Date problem: due date before invoice date.
5. Currency clash: `€` printed while the invoice states USD.

Blur, tilt and noise are tested only in golden, on real scans.

**Split:** silver is split into 10 dev invoices (used while building and for any prompt changes) and 30 test invoices (run only for the final numbers).

## Dataset pipeline

The silver set is built the same way the main pipeline works: a model produces, code checks, a human has the final say on a sample, and every step is logged.

**Generate → Validate → Render → Human audit → Freeze**

1. **Generate.** An LLM writes one invoice spec (JSON) per case from the case list, including the planted mistake for case B.
2. **Validate (code).** Every spec is checked: required fields present, line math, sum, tax and total correct for case A, and exactly the planted mistake for case B. A failing spec is regenerated.
3. **Render (code).** Each spec is filled into one of several HTML templates and printed to PDF or PNG with a headless browser. The spec becomes the answer key.
4. **Human audit.** `invoiceai dataset audit` shows a random 25% of the set (10 of 40), one at a time: the image next to its answer key. The reviewer checks that the image matches the key, that it looks like a realistic invoice, and that any planted mistake is really there, then accepts or rejects with an optional note. Every decision is appended to `audit.jsonl`.
5. **Freeze.** The set is locked and split into dev and test only after the audit passes. A reject means fixing the cause (spec, template or renderer) and auditing a new random sample.

The report states the result, for example: "40 generated, 3 regenerated by validation, 10 audited by hand, 0 rejected."

## Scoring rules

Values are compared after normalization, never as raw text. The answer key stores normalized values in the same schema as the output (for example `1450.00`, `2026-07-22`, `USD`).

- **Amounts, dates, currency:** exact match of the normalized value. `$1,450.00` and `1450.00` are the same.
- **Text fields** (vendor name, invoice number, labels, descriptions): match after ignoring case and repeated spaces, using the same `text_key` as the compare step.
- **Missing:** a field the key marks missing counts as right when the output is also missing.
- **Line items and taxes:** matched row by row, in order. A missing or extra row counts every field of that row as wrong.
- **Component eval:** each model's raw reading goes through the same normalization before scoring.
- **Invoice outcome:** the final status is compared with the expected outcome stored with each document. An invoice is "approved but wrong" when its status is approved and at least one field is wrong.
- **Stability:** the golden set runs 3 times per setup, and the report shows the spread of each metric across the runs. Silver runs once.

## Setups compared

> **Changed during the build (decisions 38 and 42).** Only the reference was run; "Sonnet alone" and "Haiku alone" come from replaying its logged readings in single-reader mode. The OCR setup was not evaluated. The local setup became two local models (Qwen 2.5-VL 7B + Gemma 3 12B), compared on the 10 dev invoices only. The table below is the original plan.

The Phase 1 design is the reference. Each alternative changes one thing, so a difference in the results can be traced to that change.

| Setup | Readers | What it tests |
| --- | --- | --- |
| Reference (Phase 1) | Sonnet 5.5 + Haiku 5.5, images | The full design |
| Sonnet alone | Sonnet 5.5, images | Whether the second model earns its cost |
| Haiku alone | Haiku 5.5, images | The cheapest cloud option |
| OCR + text LLM | Tesseract text, then Sonnet 5.5 (text only) | Whether the model needs to see the image |
| Local model | Ollama vision model (e.g. qwen2.5vl:7b), images | Free, on-device extraction |

**Single-reader mode.** In Phase 1, a single answer marks every field low and sends the invoice to review, because one reading cannot agree with anything. That would make every one-model setup send 100% to review, which is not a fair comparison. The one-model setups therefore run in single-reader mode: the same normalize, checks and decide steps, with no comparison. Only check failures send an invoice to review.

**New adapter.** The OCR setup needs one new Reader: it runs Tesseract on the page images and sends the text, not the images, to the model with the same prompt and schema.

Every setup is a config file (`evaluation/setups/*.yaml`), so adding one needs no code change.

## Eval run and report

`invoiceai-eval run` runs a setup on the chosen split and `invoiceai-eval report` writes `results/report.md`. Anyone can rerun it and get the same report structure.

The report has four parts:

1. **Summary table:** one row per setup with approved-but-wrong rate, recall, precision, false alarm rate, automation rate, field precision, field coverage, cost per invoice and latency per invoice, for golden and silver separately.
2. **Per-field breakdown:** accuracy of each field per setup, to show which fields are hard.
3. **Error list:** every miss, one line each: invoice, setup, field, expected value, actual value, and the reason (for example "date 03/04/2026 flagged as unclear"). This is where the next improvements come from.
4. **Dataset notes:** set sizes, the audit result, and the caveats.

**Caveats stated in the report:**

- The numbers are small: one miss out of 18 is already 6%, so results show direction, not precise rates.
- Silver invoices are clean renders made by a model, which may make them easier than real invoices. Golden is reported separately for that reason.
- The golden labels and the dev set were seen while building, so they are not fully blind.

**Estimated cost:** about 58 invoices × 4 cloud setups × about 3 cents, plus 3 golden repeats, is roughly $10 in total. The local model costs nothing.

## Project layout additions

Evaluation code lives in its own package, `evaluation/`, next to `invoiceai/`, so the main pipeline stays clean. The pipeline itself gets only two small additions: the OCR reader and single-reader mode.

```
invoiceai/
  adapters/ocr_reader.py     Tesseract text + text-only LLM (new Reader)
  pipeline.py                single-reader mode (config flag)
  cli.py                     invoiceai-eval run / report / dataset ... (separate entry point)
evaluation/
  dataset/
    generate.py              LLM writes silver specs from the case list
    validate.py              code checks each spec
    render.py                spec -> HTML template -> PDF / PNG
    templates/*.html         several invoice layouts
    degrade.py               golden damaged copies (blur, tilt, noise, low-res)
    tamper.py                golden broken copies (white box + new number)
    audit.py                 human audit, writes audit.jsonl
  score.py                   compare output with answer key
  run.py                     run every setup over a split
  report.py                  write the report
  setups/*.yaml              one config per setup
datasets/
  golden/                    images + hand-written answer keys
  silver/                    specs, rendered files, audit.jsonl, split.json
results/
  report.md                  the eval report
  runs/                      raw outputs per setup and run
tests/evaluation/            scoring and validation tests, no API calls
```

The package is named `evaluation`, not `eval`, because `eval` is a Python built-in.

## Implementation plan

Twelve reviewable commits, in order. Scoring comes before the datasets so every dataset step can be tested against it as it lands.

| # | Commit | Contents |
| --- | --- | --- |
| 1 | Single-reader mode | Config flag in the pipeline: one reader, no comparison, same checks and decide. Tests. |
| 2 | OCR reader | `ocr_reader.py`: Tesseract text plus text-only LLM call, same prompt and schema. Tests with a fake client. |
| 3 | Scoring | Answer-key format, `score.py` with the scoring rules, field outcomes (right, wrong, sent to human), invoice outcome. Tests. |
| 4 | Golden answer keys | Hand-written keys for the 3 real samples. |
| 5 | Golden damaged and broken copies | `degrade.py` (4 kinds of damage) and `tamper.py` (planted number), with their labels and expected outcomes. |
| 6 | Silver generate and validate | Case list, `generate.py` (LLM writes specs), `validate.py` (code checks each spec, regenerates failures). Tests for the validator. |
| 7 | Silver render | HTML templates and `render.py` to PDF and PNG. |
| 8 | Human audit and freeze | `invoiceai dataset audit`, `audit.jsonl`, the dev/test split, the frozen silver set. |
| 9 | Eval runner | `run.py` and `evaluation/setups/*.yaml` for the 5 setups; golden repeated 3 times. |
| 10 | Report | `report.py`: summary table, per-field breakdown, error list, dataset notes. |
| 11 | Results | Run the full eval on the test split; commit `results/report.md` and the raw runs. |
| 12 | README and decisions | Evaluation section, updated limitations and next steps, new entries in the decision log. |
