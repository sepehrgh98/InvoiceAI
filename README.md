# InvoiceAI

Extracts key fields from invoice PDFs and images into structured JSON, and says when a person needs to check the result.

Two Claude models read each invoice independently. Plain Python then converts their text to typed values, compares the two readings, checks the numbers and dates, and decides: **approved**, or **needs review** with every doubtful field marked and explained. A small review command lets a person resolve those fields.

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
pytest                            # 435 tests, no API calls
```

### 4. Reproduce the evaluation

The datasets and the raw runs are committed, so the report can be rebuilt without any API call:

```bash
invoiceai-eval report --split test        # rewrites results/report.md from results/runs/
```

To run the evaluation again (calls the models):

```bash
invoiceai-eval run --split test --setups reference     # golden x3 + silver test, about $2
invoiceai-eval run --split dev  --setups local-qwen    # local models need Ollama and the model pulled
invoiceai-eval report --split test
```

Setups are config files in [evaluation/setups/](evaluation/setups/): `reference` (Sonnet + Haiku), `local` (Qwen + Gemma), `local-qwen`, `local-gemma`.

### 5. Rebuild the datasets (optional)

Not needed to run anything above. Needs extra tools: Tesseract (`brew install tesseract`), a headless browser (`playwright install chromium`) and `OPENAI_API_KEY` in `.env` for the spec generator.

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
3. **Normalize.** Code, not the model, turns printed text into typed values: `$1,450.00` → `1450.00`, `22.07.2026` → `2026-07-22`, `€` → `EUR`. Anything that cannot be converted with certainty (`03/04/2026`, `1,234`, `$` alone) is left empty and flagged, never guessed.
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

The JSON output for each sample invoice from the brief. All three are approved, with every field `high` and no issues; every value was checked by hand against the printed invoice.

| Invoice | JSON output | Total | What it exercises |
| --- | --- | --- | --- |
| Maple Tech (PDF) | [01_maple_tech_invoice_sample.pdf.json](outputs/approved/01_maple_tech_invoice_sample.pdf.json) | $2,816.89 CAD | two taxes incl. QST 9.975%; quantity `4 hrs`; `$` with CAD |
| Atlas Office (PNG) | [02_atlas_office_invoice_sample.png.json](outputs/approved/02_atlas_office_invoice_sample.png.json) | $1,569.63 USD | no due date; item codes; tax rounding 119.625 → 119.63 |
| Nordlicht Labs (PDF) | [04_nordlicht_labs_invoice_sample.pdf.json](outputs/approved/04_nordlicht_labs_invoice_sample.pdf.json) | €1,176.00 EUR | no due date; no line items, so line checks are skipped |

Each model's raw reading is logged in [outputs/readings.jsonl](outputs/readings.jsonl). The failure path was also exercised for real: a run with no API credit sent all three invoices to `needs_review` with the API error as the issue, and the batch continued.

## Evaluation

### What I measured

Two questions: **did the models read the fields right**, and **did the system send the right invoices to a human?** The second one matters more. The worst outcome is an invoice approved with a wrong value, so the headline metric is the **approved-but-wrong rate**, and the target is zero. Full design: [docs/eval-design.md](docs/eval-design.md).

### The data

| Set | How it was made | Invoices |
| --- | --- | --- |
| Golden | The 3 real samples + 12 damaged copies (blur, tilt, noise, low resolution) + 3 copies with one printed number changed. Keys written by hand. | 18, run 3 times |
| Silver | An LLM from a different provider than the models under test wrote invoice specs; code rendered them, so the keys are exact. 25 tricky but correct, 15 with one planted mistake. 10 of 40 audited by hand, 0 rejected. | 40 (10 dev / 30 test) |

### Results

"Alone" rows replay that model's own reading from the same run through the same checks, without the second model. Automation is below 100% by design: the broken invoices must go to review.

**Golden (18 real invoices × 3 runs)**

| Setup | Approved but wrong | Recall | False alarms | Automation | Field precision | $ / invoice | s / invoice |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sonnet + Haiku (built) | 0% | 100% | 0% | 83.3% | 100% | $0.0272 | 4.3 |
| Sonnet alone | 0% | 100% | 0% | 83.3% | 100% | $0.0259 | 4.2 |
| Haiku alone | 0% | 100% | 0% | 83.3% | 100% | $0.0013 | 2.9 |
<!-- local model rows go here -->

**Silver test (30 generated invoices)**

| Setup | Approved but wrong | Recall | False alarms | Automation | Field precision | $ / invoice | s / invoice |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sonnet + Haiku (built) | 0% | 100% | 5.3% (1 of 19) | 60.0% | 100% | $0.0311 | 5.2 |
| Sonnet alone | 0% | 100% | 5.3% (1 of 19) | 60.0% | 100% | $0.0295 | 5.2 |
| Haiku alone | 0% | 100% | 5.3% (1 of 19) | 60.0% | 100% | $0.0015 | 3.6 |
<!-- local model rows go here -->

Per-field accuracy, every error and the dataset notes: [results/report.md](results/report.md).

### What I learned

1. **The safety goal held.** Nothing was approved with a wrong value, and every broken invoice was caught, in every setup.
2. **The second model did not pay off on this data.** Haiku alone matched the two-model design exactly, at about 1/20 of the cost ($0.0015 vs $0.031 per silver invoice) and faster. The math checks caught every planted mistake on their own.
3. **That says more about the data than about the idea.** The models almost never misread anything. The second model is there to catch random misreads on hard documents, and this data had none. Proving or disproving its value needs messier real invoices.
4. **The eval found a real bug.** A correct yen invoice went to review because `¥30,600` matches the "`1,234` is ambiguous" rule, which does not know that yen has no decimals. The unit tests did not catch it; the eval did. The fix is currency-aware number parsing.

## Limitations

### The system

- **Shared mistakes.** If both models misread the same character the same way and the numbers still add up, nothing catches it. Using two different models reduces this; it does not remove it.
- **Zero-decimal currencies.** Amounts such as `¥30,600` are flagged as ambiguous, because the `1,234` rule does not know the currency (found by the evaluation).
- **Formats.** Dates: ISO, dotted (always day first), slash/dash only when the order is certain, English month names, four-digit years. Currency: a fixed list of common ISO codes; `$` and `¥` alone are treated as ambiguous.
- **Rules not covered.** Compound taxes (tax on tax); a tax-plausibility check (needs the vendor's country); `US$` vs `C$` both count as "a dollar" in the currency check.
- **Scope.** Only the requested fields plus item codes; references such as service order numbers (Nordlicht `SO-9927`) are not extracted. Multi-page documents are sent in one call. The OCR reader is built but was not evaluated.
- **Review** is a terminal command, and it cannot fix an invoice when no model produced a reading (the file has to be fixed and run again).

### The evaluation

- **Small numbers.** One miss in 18 golden invoices is already 6%. The results show direction, not precise rates.
- **Silver may be easier than real invoices.** The invoices are clean renders of model-written content, and 19 of the 40 share the same invoice date. Golden is reported separately for this reason.
- **Not hard enough.** Even the damaged golden copies did not make the models misread, so the value of the second model could not be measured.
- **Not fully blind.** The golden labels and the silver dev set were seen while building.

## Next steps

1. **Evaluation (Phase 2):** a hand-labelled golden set (the samples and degraded copies) plus a synthetic set with exact labels; measure field accuracy and whether `needs_review` is raised exactly when it should be; compare against a single model and a local Ollama model.
2. **Cost:** prompt caching of the fixed system prompt; smaller page images; read with Haiku first and call Sonnet only when needed. Measure each against the evaluation.
3. **Coverage:** service order / purchase order numbers, compound taxes, more date and number formats as real invoices require.
4. **Operations:** a database Writer (a drop-in adapter) once volume requires it; use `corrections.jsonl` to find which fields and models fail most.

## Project layout

```
invoiceai/
  models.py          the schema
  ports.py           Loader, Reader, Writer, Check interfaces
  pipeline.py        wires everything; build_pipeline(config)
  cli.py             invoiceai run / review
  core/              pure: normalize, compare, checks/, decide
  adapters/          loaders, claude_reader, ollama_reader, vlm (shared), json_writer
  review/session.py  the human review step
  prompts/extract.md the prompt, the same for every model
tests/               mirrors the package; no API calls
outputs/             results, readings log
docs/                design and decision log
```

## AI tools used

The design, the decisions and their trade-offs ([docs/decisions.md](docs/decisions.md)) are mine. [Claude Code](https://claude.com/claude-code) helped implement the code, commit by commit, following [docs/design.md](docs/design.md): each step was planned and approved before it was written, then reviewed and tested. Claude Sonnet 5.5 and Claude Haiku 5.5 are the models the pipeline uses at run time.
