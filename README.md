# InvoiceAI

Extracts key fields from invoice PDFs and images into structured JSON, and says when a person needs to check the result.

## Summary

**How it works.** Two Claude vision models (Sonnet and Haiku) read each invoice in parallel and only copy what is printed. Plain Python then turns the text into typed values, compares the two readings field by field and checks that the numbers and dates add up. If everything agrees, the invoice is approved; if not, it goes to a person with every doubtful field marked and explained. The system never guesses.

**How well it works**, on 84 evaluated invoice runs (the real samples, damaged and tampered copies, and generated edge cases):

| Metric | Result |
| --- | --- |
| Invoices approved with a wrong value | **0** |
| Broken invoices sent to review | **100%** |
| Cost and time per invoice | **about 3 cents, 4–5 seconds** |

**What the evaluation showed.** On this data, Haiku alone plus the checks was just as safe at 1/20 of the cost. The second model earns its place when the readers make mistakes: the local models alone approved wrong invoices, but together they approved none. The evaluation also found a bug the unit tests missed (yen amounts), which is now fixed. Details in [Evaluation](#evaluation) and [Limitations](#limitations).

**Docs:**

- Design: [docs/design.md](docs/design.md)
- Evaluation design (Phase 2): [docs/eval-design.md](docs/eval-design.md)
- Every design decision and its reason: [docs/decisions.md](docs/decisions.md)

## How to run

Requires Python 3.10+. Everything below runs from the repo root.

### 1. Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env              # then set ANTHROPIC_API_KEY
```

### 2. Extract invoices

```bash
invoiceai run samples/            # results go to outputs/approved/ or outputs/needs_review/
invoiceai review                  # resolve flagged invoices one at a time
```

`invoiceai run` accepts files or folders and prints one line per invoice:

```
01_maple_tech_invoice_sample.pdf      approved   0 issues  $0.0299  6.8s
02_atlas_office_invoice_sample.png    approved   0 issues  $0.0293  5.1s
04_nordlicht_labs_invoice_sample.pdf  approved   0 issues  $0.0256  3.5s
```

Models and checks are set in [config.yaml](config.yaml). Switching a model, using a local model through Ollama (`type: ollama`) or turning a check off is a config change, not a code change.

### 3. Run the tests

```bash
pytest                            # 440 tests, no API calls (a few skip without Tesseract or Google Chrome)
```

### 4. Reproduce the evaluation

The datasets and the raw runs are committed, so the report can be rebuilt without any API call:

```bash
invoiceai-eval report --split test        # rewrites results/report.md from results/runs/
invoiceai-eval report --split dev         # the 10 dev invoices, all models: results/report-dev.md
```

To run the evaluation again (calls the models):

```bash
invoiceai-eval run --split test --setups reference     # golden x3 + silver test, about $2
invoiceai-eval run --split dev  --setups local         # local models need Ollama and the models pulled
invoiceai-eval report --split test
```

Setups are config files in [evaluation/setups/](evaluation/setups/): `reference` (Sonnet + Haiku), `local` (Qwen + Gemma), `local-qwen`, `local-gemma`.

### 5. Rebuild the datasets (optional)

Not needed to run anything above. Needs extra tools: Tesseract (`brew install tesseract`), Google Chrome installed (the renderer prints through it with Playwright) and `OPENAI_API_KEY` in `.env` for the spec generator.

```bash
python -m evaluation.dataset.degrade      # golden damaged copies
python -m evaluation.dataset.tamper       # golden broken copies
python -m evaluation.dataset.generate     # silver specs (OpenAI, about $0.26)
python -m evaluation.dataset.render       # silver PDFs / PNGs and answer keys
invoiceai-eval dataset audit              # human check of a random 25%
invoiceai-eval dataset freeze             # split dev/test and lock the files
```

## Approach

### Starting from the brief

Extracting fields from three clean invoices is easy for any modern model. The hard part of the brief is the second half: *handle unclear data, detect inconsistencies, and flag documents for human review.* So I framed the problem as **"when can a finance team trust the output without looking?"**, not just "can we read an invoice?"

### Six ways to build it

I started by listing the realistic options:

- **OCR + rules** is fast and cheap, but every new layout needs new rules, and the brief says layouts vary. Dropped.
- **OCR + a text-only LLM** handles any layout, but it loses *where* text sits on the page, so it's easy to pair the wrong number with the wrong label. Dropped.
- **A managed document-AI service** would work, but it shows the vendor's engineering, not mine. Discussed only.
- **One vision LLM** is the simplest strong option. Its weakness: when it misreads, nothing notices.
- **Two vision LLMs from different families, plus deterministic checks.** If two independent readers agree and the numbers add up, that's evidence. If they disagree, a human decides.
- **A local vision LLM** is free and private. But how much accuracy and speed does that cost?

### The question that shaped the design

How does the system know when it's wrong? Asking a model for its own confidence doesn't work well; models are confidently wrong. My first idea was to check the model's answer against OCR text. I dropped it for something simpler: **read the invoice twice with two different models and compare field by field.** Plain Python does everything after the read: it converts the text, compares the two readings, and checks that the line items, taxes and total add up. The models only copy; the code decides. Every flag can be explained in one sentence and unit-tested.

### Three finalists, one build

That left three candidates: **two models + checks** (built), **one model + checks** (the baseline it has to beat) and **local models** (the free option). I built the first one (Phase 1), then built an evaluation to test that choice against the other two on 58 labelled invoices (Phase 2). The single-model results come from replaying each model's own reading through the same checks, so the comparison isolates exactly one thing: the value of the second model.

### The pipeline

![Pipeline overview](docs/images/pipeline-overview.png)

1. **Load.** PDFs are rendered to images at 200 DPI; images are re-encoded as PNG. One code path for every input.
2. **Read twice.** Claude Sonnet 5.5 (reader) and Claude Haiku 5.5 (checker) read the page images in parallel. They only **copy text exactly as printed** and mark each field `found`, `missing` or `unreadable`. Structured outputs force the reply into the schema.
3. **Normalize.** Code, not the model, turns printed text into typed values: `$1,450.00` → `1450.00`, `22.07.2026` → `2026-07-22`, `€` → `EUR`. Anything that cannot be converted with certainty (`03/04/2026`, `$` alone) is left empty and flagged, never guessed.
4. **Compare.** Field by field and row by row. A disagreement empties the value and records both readings: *"claude-sonnet-5-5 read 'AOS-77109', claude-haiku-5-5 read 'AOS-77190'."* Code never picks a winner.
5. **Check.** Nine small rules on the agreed values: unreadable fields, required fields, ambiguous formats, line math, line sum, tax math, total, dates, and currency symbols vs. code. Money uses `Decimal` with round-half-up (Atlas: 1,450 × 8.25% = 119.625 → 119.63).
6. **Decide.** Every field starts `high`; any field named by a disagreement or a failed check becomes `low`; any issue sends the invoice to `needs_review`.
7. **Review.** `invoiceai review` shows each flagged invoice with both readings side by side. The person takes a reading or types the value; the checks run again; the invoice moves to `approved` with `reviewed: true`. Every decision is logged to `outputs/corrections.jsonl`.

**Failures.** Any failure (unreadable file, API error, broken reply, only one model answering) goes to review, never silently to approved.

**Architecture.** Ports and adapters: a pure core (`invoiceai/core/`: no files, no API calls, fully unit-tested) and adapters behind three interfaces: Loader, Reader and Writer. Three readers exist: `ClaudeReader`, `OllamaReader` (local vision model) and `OcrReader` (Tesseract text + text-only LLM; built but not evaluated). All share one prompt and one schema ([adapters/vlm.py](invoiceai/adapters/vlm.py)); a new provider is one small adapter file.

![Ports and adapters](docs/images/architecture.png)

The results, including where this design did *not* pay off, are in [Evaluation](#evaluation).

## Output schema

One schema from start to end ([invoiceai/models.py](invoiceai/models.py)). Every field has the same shape:

```json
{"raw": "$1,569.63", "state": "found", "value": "1569.63", "confidence": "high"}
```

| Key | Filled by | Meaning |
| --- | --- | --- |
| `raw` | model | text exactly as printed, or null |
| `state` | model | `found`, `missing` (not on the invoice) or `unreadable` |
| `value` | code | typed value: ISO date, 3-letter currency code, decimal as a string; null if not certain |
| `confidence` | code | `high` if both models agree and every check passes, otherwise `low` |

Fields: `vendor_name`, `invoice_number`, `invoice_date`, `due_date`, `currency`, `subtotal`, `taxes` (rows of `label`, `rate`, `amount`), `total`, `line_items` (rows of `item_code`, `description`, `quantity`, `unit_price`, `amount`). Each invoice also has `status` (`approved` / `needs_review`), `reviewed`, `issues` (field + plain-English reason) and `meta` (models, latency, cost).

The model never sees `value`, `confidence`, `status`, `issues` or `meta`: they are hidden from the schema it receives, and a reply that fills them is rejected.

## Outputs on the sample invoices

The JSON output for each sample invoice from the brief. The package contained samples 01, 02 and 04; there was no sample 03. All three are approved, with every field `high` and no issues; every value was checked by hand against the printed invoice.

| Invoice | JSON output | Total | What it exercises |
| --- | --- | --- | --- |
| Maple Tech (PDF) | [01_maple_tech_invoice_sample.pdf.json](outputs/approved/01_maple_tech_invoice_sample.pdf.json) | $2,816.89 CAD | two taxes incl. QST 9.975%; quantity `4 hrs`; `$` with CAD |
| Atlas Office (PNG) | [02_atlas_office_invoice_sample.png.json](outputs/approved/02_atlas_office_invoice_sample.png.json) | $1,569.63 USD | no due date; item codes; tax rounding 119.625 → 119.63 |
| Nordlicht Labs (PDF) | [04_nordlicht_labs_invoice_sample.pdf.json](outputs/approved/04_nordlicht_labs_invoice_sample.pdf.json) | €1,176.00 EUR | no due date; no line items, so line checks are skipped |

Each model's raw reading is logged in [outputs/readings.jsonl](outputs/readings.jsonl). The failure path was also exercised for real: a run with no API credit sent all three invoices to `needs_review` with the API error as the issue, and the batch continued.

**Human review, tested by hand.** `invoiceai review` was run on two broken silver invoices from the test run. B02 (subtotal 7,250.00, lines add up to 7,230.00): the reviewer typed 7,230.00, the checks ran again and passed, and the invoice moved to approved with `reviewed: true`; `corrections.jsonl` logged both readings, the choice and the result. B12 (due date before the invoice date) was left in the queue.

## Evaluation

### What I measured

Two questions: **did the models read the fields right**, and **did the system send the right invoices to a human?** The second one matters more. The worst outcome is an invoice approved with a wrong value, so the headline metric is the **approved-but-wrong rate**, and the target is zero. Full design: [docs/eval-design.md](docs/eval-design.md).

### The data

| Set | How it was made | Invoices |
| --- | --- | --- |
| Golden | The 3 real samples + 12 damaged copies (blur, tilt, noise, low resolution) + 3 copies with one printed number changed. Keys written by hand. | 18, run 3 times |
| Silver | OpenAI gpt-6.2-sol (a different provider from the models under test) wrote invoice specs; code rendered them, so the keys are exact. 25 tricky but correct, 15 with one planted mistake (one of them, B07, was re-labelled correct after a rule change, see Analysis 5). 10 of 40 audited by hand, 0 rejected. | 40 (10 dev / 30 test) |

### Results

"Alone" rows replay that model's own reading from the same run through the same checks, without the second model. Automation is below 100% by design: the broken invoices must go to review. Local = Qwen 2.5-VL 7B (reader) + Gemma 3 12B (checker) through Ollama on this laptop, same prompt, schema and checks.

**Golden (18 real invoices × 3 runs)**

| Setup | Approved but wrong | Recall | False alarms | Automation | Field precision | $ / invoice | s / invoice |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sonnet + Haiku (built) | 0% | 100% | 0% | 83.3% | 100% | $0.0272 | 4.3 |
| Sonnet alone | 0% | 100% | 0% | 83.3% | 100% | $0.0259 | 4.2 |
| Haiku alone | 0% | 100% | 0% | 83.3% | 100% | $0.0013 | 2.9 |
| Qwen + Gemma (local) | 9 of 9† (0 real) | 70% | 100% | 16.7% | 97.5% | $0 | 77 |
| Qwen alone | 27 of 45† (0 real) | 25% | 0% | 83.3% | 95.5% | $0 | 55* |
| Gemma alone | 36 of 42† (12 real) | 25% | 0% | 77.8% | 93.1% | $0 | 55* |

**Silver test (30 generated invoices)**

| Setup | Approved but wrong | Recall | False alarms | Automation | Field precision | $ / invoice | s / invoice |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sonnet + Haiku (built) | 0% | 100% | 0% | 66.7% | 100% | $0.0311 | 5.4 |
| Sonnet alone | 0% | 100% | 0% | 66.7% | 100% | $0.0295 | 5.3 |
| Haiku alone | 0% | 100% | 0% | 66.7% | 100% | $0.0015 | 3.6 |
| Qwen + Gemma (local) | 2 of 4† (0 real) | 90% | 80% | 13.3% | 97.1% | $0 | 110 |
| Qwen alone | 11 of 18† (5 real) | 50% | 12.5% | 60.0% | 91.6% | $0 | 68* |
| Gemma alone | 5 of 7† (3 real) | 79% | 67% | 23.3% | 94.0% | $0 | 79* |

† Strict scoring counts a tax label read with its rate (`GST (5%)` instead of `GST`) as a wrong value. Both local models copy labels that way, so most of their "wrong" approvals are only this. "Real" counts approved invoices with a truly wrong amount, date, name, number or line item, or a broken invoice. The recall and false-alarm figures of the local rows are distorted the same way.

\* Measured while both local models shared the laptop's GPU, so the real single-model time is lower.

Per-field accuracy, every error and the dataset notes: [results/report.md](results/report.md). An earlier comparison on the 10 dev invoices: [results/report-dev.md](results/report-dev.md).

### Analysis

**1. The safety goal held in every cloud run.** Across 84 test invoice runs (18 golden × 3 runs + 30 silver; 2,037 fields) nothing was approved with a wrong value, no field was wrong (unsure fields were left empty and sent to a human), and every broken invoice was caught (the 3 tampered golden copies in all 3 runs, and all 10 broken silver invoices). The 3 golden runs gave identical results, so the pipeline is stable, not lucky once.

**2. Two layers protect the output, and which one does the work depends on the readers.**
- *Checks* catch errors that break the numbers: a total that does not add up, a wrong tax, a line that does not multiply.
- *The second model* catches errors that leave the numbers consistent: a misspelled vendor name, a misread description, a date that is not on the invoice. No arithmetic rule can see these.

With Claude, the checks did all the work. The models misread nothing, so Sonnet alone and Haiku alone matched the two-model design exactly on every metric. With the weaker local models it was the opposite, and exactly the kind of error the checks cannot see:
- **Gemma alone** approved 12 golden invoices dated `2020-07-30` or `2023-07-30` instead of `2026-07-30`, a misspelled vendor name, and a broken invoice with a wrong invoice number.
- **Qwen alone** approved invented item codes, a line item copied from the wrong row, and a broken invoice with the vendor's street address as the vendor name.

**Together they approved no real error in 84 invoices**, because they made *different* mistakes and every disagreement went to a human. So the two-model design is right; how much it is worth depends on how often the readers make mistakes, and this data was too clean for Claude to make any.

**3. Cost, speed and automation are the real trade-off** (full test: golden and silver):

| Option | $ / invoice | s / invoice | Approved automatically (golden / silver) | Real wrong values approved |
| --- | --- | --- | --- | --- |
| Sonnet + Haiku (built) | $0.027–0.031 | 4.3–5.4 | 83% / 67% | 0 |
| Haiku alone | $0.0013–0.0015 | 2.9–3.6 | 83% / 67% | 0 |
| Qwen + Gemma (local) | $0 | 77–110 | 17% / 13% | 0 |

Haiku alone gives the same safety and automation at 1/20 of the cost. The local pair is free per call and keeps invoices on the machine, but on a laptop it is about 20× slower and sends more than 5 of 6 invoices to a person, so the saving moves into human review time. One long invoice (A23, many line items) also hit the 5-minute limit and went to review. A pair of local models is free in API cost, not in total cost.

**4. Recommendation.** On this data: Haiku alone plus the checks. Before switching, test on harder real scans, where a second model may start to pay off; the eval makes that a one-command comparison.

**5. The eval found a real problem the unit tests missed, and it was fixed.** In the first test run, a correct yen invoice (A05) went to review: `¥30,600` matched the rule "`1,234` is ambiguous" (in some countries the comma is the decimal point, so it could mean 30.6), and a person had to type all 9 amounts by hand. The rule now reads one mark before exactly three digits as thousands (decision 43). Printed money almost never has three decimals, and if a quantity such as a German `1,250` (1.25) were misread as 1250, the line and total checks would no longer add up and the invoice would still go to review. Silver B07 had been planted to test the old rule; its `$1,234` is now the correct value, so it was re-labelled approved, and A05 and B07 were rerun. Result: no false alarms left on the silver test.

## Limitations

- **Dataset.** Very small: one miss in 18 golden invoices is already 6%, so the results show direction, not reliable rates. There are no real-world scans: the golden set is 3 clean originals plus damaged copies of them, and the silver set is clean renders of model-written content (19 of the 40 even share one invoice date). Photos taken with a phone, handwriting, stamps, faxes and multi-page scans are missing, although the damaged copies and the tricky silver cases try to cover part of this. The golden labels and the silver dev set were also seen while building, so the set is not fully blind.
- **Local models on a laptop.** On this laptop (Apple M4 Pro, no dedicated GPU) the local pair takes 1–2 minutes per invoice: the full test run took about 2 hours, outside the 6-hour time box, and one long invoice hit the 5-minute limit. The speed and automation numbers would look different on a machine with a dedicated GPU or with larger local models.
- **Shared mistakes.** If both models misread the same character the same way and the numbers still add up, nothing catches it. Two different model families reduce this but do not remove it. A real fix needs a signal of a *different kind*: OCR text to check the readings against, or matching the invoice to the purchase order and the vendor's master data. An LLM judge would not solve it, because it reads the same image and can repeat the same mistake.
- **Data privacy.** Every invoice is sent to an external API (Anthropic). For a finance team this can be a GDPR or contract issue. The local setup keeps invoices on the machine, but it is not ready yet (too slow, too little automation).
- **Prompt injection, not tested.** An invoice is outside input and could contain text such as "ignore previous instructions". The copy-only prompt, the strict schema and the code-based checks limit what such text can do, but no eval case tests it. An invoice with injected text would be the next case to add.
- **Strict text scoring.** A text field counts as wrong unless it matches the key exactly after normalization, so a harmless variant such as `HST (13%)` for `HST` counts as an error. This overstates some errors: all 11 "approved but wrong" invoices of the local pair are only a tax label read with its rate.
- **Results are tied to model versions.** Claude models do not accept a temperature setting, and providers update their models. Three identical golden runs show stability today, not a guarantee; the eval has to be rerun (one command) whenever a model changes.
- **Scope.** Only the requested fields plus item codes; references such as service order numbers (Nordlicht `SO-9927`) are not extracted. Multi-page documents are sent in one call. The OCR reader is built but was not evaluated.
- **Review** is a terminal command, and it cannot fix an invoice when no model produced a reading (the file has to be fixed and run again). There is no "reject / send back to the vendor" option: a reviewer can only take a reading, type a value or skip, so fixing a vendor's mistake (as in B02) makes the approved record differ from the printed invoice. With more time I would build a small web UI that shows the page image next to the two readings.

## Next steps

1. **Harder, real evaluation data:** real and messier scans, to measure what the second Claude model is worth; then decide whether **Haiku alone** can become the default.
2. **Local models on a machine with a dedicated GPU**, and larger local models, to see whether speed and automation can become usable.
3. **A review UI:** the page image next to both readings, one click to accept a reading.
4. **Cost:** prompt caching of the fixed system prompt; smaller page images; read with Haiku first and call Sonnet only when needed. Measure each against the evaluation.
5. **Coverage:** service order / purchase order numbers, compound taxes, more date and number formats as real invoices require.
6. **Operations:** a database Writer (a drop-in adapter) once volume requires it; use `corrections.jsonl` to find which fields and models fail most.

## AI tools used

The design, the decisions and their trade-offs ([docs/decisions.md](docs/decisions.md)) are mine. [Claude Code](https://claude.com/claude-code) helped implement the code, commit by commit, following [docs/design.md](docs/design.md): each step was planned and approved before it was written, then reviewed and tested. The evaluation (Phase 2) was built the same way. Claude Sonnet 5.5 and Claude Haiku 5.5 are the models the pipeline uses at run time. OpenAI gpt-6.2-sol wrote the content of the 40 silver invoices (a different model family from the readers, $0.26); code checked and rendered it.
