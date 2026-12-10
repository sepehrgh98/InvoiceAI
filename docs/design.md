# InvoiceAI: Phase 1 pipeline design

Two Claude models read each invoice independently; plain Python compares their readings, checks the numbers, and sends anything uncertain to a human with both readings shown.

## Overview

![Phase 1 pipeline: 2 model calls, 1 deterministic decision](images/pipeline-overview.png)

The two models only read and copy; they never judge. Everything from Normalize onward is plain Python, so every flag can be unit-tested and explained.

## Architecture and modules

The design is **ports and adapters** (hexagonal architecture). The core is pure, deterministic Python and knows nothing about Claude, PDFs or files. The outside world plugs in through three ports, so adding a model, a file type or a check never changes the core.

![Ports and adapters: 3 ports, 1 pure core](images/architecture.png)

**Ports** are fixed interfaces; **adapters** are swappable implementations behind them.

| Port | Takes and returns | Phase 1 adapters | Later adapters |
| --- | --- | --- | --- |
| Loader | A file path in, a list of page images out | PdfLoader (renders at 200 DPI), ImageLoader | Multi-page TIFF, email attachments |
| Reader | Page images in, one Invoice out (raises ReaderError on failure) | ClaudeReader, used twice: Sonnet 5.5 as reader, Haiku 5.5 as checker; OllamaReader for a local model (option E) | OcrLlmReader (option B), other providers |
| Writer | A final result in, saved somewhere | JsonFileWriter | Review queue, database |

**Core** (no I/O, no model calls, fully unit-tested):

| Component | Job |
| --- | --- |
| `normalize` | Printed text to typed values (pure functions) |
| `compare` | Two normalized readings to agreed values plus disagreements |
| `checks` | A list of small `Check` classes, each `run(invoice) -> list[Issue]` |
| `decide` | Issues to per-field confidence and the document status |
| `Pipeline` | Wires the ports and the core together |

**Wiring by config.** One config file names the reader model, the checker model and the active checks, and the pipeline is assembled from it at start-up. Swapping a model or turning a check off is a config change, not a code change. The loader is picked by file extension.

**Kept deliberately simple:** plain Python interfaces (Protocols), no dependency-injection framework, no plug-in discovery.

**Models copy, code converts.** The readers only copy text exactly as printed; `normalize` does all conversion. For example, a reader returns `"$1,450.00"` and `normalize` turns it into `1450.00`. This keeps the model a pure reader and makes conversion testable. A date like `03/04/2026` is flagged as ambiguous by code instead of silently guessed by a model.

## Schema

One schema is used from start to end: the LLM receives it for extraction, and every output JSON follows it. It holds exactly the nine fields the brief asks for. The LLM fills `raw` and `state`; our code fills `value`, `confidence`, `status`, `issues` and `meta`, and those keys are hidden from the LLM.

**Every field has this shape:**

```
{
  "description": "what this field means (fixed in the schema, sent to the LLM)",
  "raw":         "text as printed",
  "state":       "found | missing | unreadable",
  "value":       "clean typed value",
  "confidence":  "high | low"
}
```

**The invoice** (each `Field` is the shape above):

```
{
  "vendor_name":    Field<string>,
  "invoice_number": Field<string>,
  "invoice_date":   Field<date>,
  "due_date":       Field<date>,
  "currency":       Field<code>,
  "subtotal":       Field<decimal>,

  "taxes": {
    "state": "found | missing | unreadable",
    "items": [
      {
        "label":  Field<string>,
        "rate":   Field<decimal>,
        "amount": Field<decimal>
      }
    ]
  },

  "total": Field<decimal>,

  "line_items": {
    "state": "found | missing | unreadable",
    "items": [
      {
        "item_code":   Field<string>,
        "description": Field<string>,
        "quantity":    Field<decimal>,
        "unit_price":  Field<decimal>,
        "amount":      Field<decimal>
      }
    ]
  },

  "status":   "approved | needs_review",
  "reviewed": true | false,
  "issues": [
    {
      "field":  "total",
      "reason": "plain-English reason"
    }
  ],
  "meta": {
    "models":     ["claude-sonnet-5-5", "claude-haiku-5-5"],
    "latency_ms": 0,
    "cost_usd":   "0.00"
  }
}
```

| Key | Filled by | Meaning |
| --- | --- | --- |
| `raw` | LLM | The text exactly as printed, or null |
| `state` | LLM | `found` (read it), `missing` (not on the page), `unreadable` (on the page but cannot be read) |
| `value` | Code | `raw` converted to the field's type; null if it cannot be converted with certainty |
| `confidence` | Code | `high` if both models agree and every check passes; otherwise `low` |
| `status` | Code | `needs_review` if any field is low; otherwise `approved` |
| `reviewed` | Code | true once a person has resolved the issues in the review step; false otherwise |
| `issues` | Code | One entry per failed check: which field, and why, in plain English |
| `meta` | Code | Models used, latency and cost, for the evaluation |
| `description` | Schema (fixed) | What the field means, written once in the schema and sent to the LLM; never changes per invoice |

**Types.** `raw` is always a string. `value` has the field's type: invoice number is a string, not an integer (letters, leading zeros); dates are ISO `YYYY-MM-DD`; currency is a 3-letter ISO code; money and quantities are decimals written as strings, never floats.

## Normalization

Code converts each `raw` value to its type. Anything that cannot be converted with certainty gets `value: null` and `confidence: low`; it is never guessed.

| Type | Raw examples | Value | Flagged as ambiguous |
| --- | --- | --- | --- |
| Amount | `$1,450.00`, `1.234,56 €`, `¥30,600` | `1450.00` | `1,23,4` (bad grouping), two numbers in one field. `1,234` is read as thousands (decision 43) |
| Date | `Jul 22, 2026`, `22.07.2026` | `2026-07-22` | `03/04/2026` (March 4 or April 3?) |
| Currency | `USD`, `€` | `USD`, `EUR` | `$` alone (USD, CAD, AUD…) |

Money math uses `Decimal` with round-half-up, never floats. Atlas's tax is 1,450 × 8.25% = 119.625, printed as 119.63; Python's default rounding would give 119.62 and raise a false alarm.

## Verify step

Every field starts at `high`. Any failed check sets it to `low` and adds an issue explaining why. Any `low` field sends the document to human review.

**1. Compare the two readings** (after normalization)

- Header fields: equal values, or both `missing`, count as agreement.
- Taxes and line items: same number of rows, then row by row. Amounts must match exactly; text must match after normalization.
- A disagreement makes the field `low`, and the issue shows both readings: *"Invoice number: Sonnet read AOS-77109, Haiku read AOS-77190."* The human decides.

**2. Checks on the agreed values**

| Check | Rule |
| --- | --- |
| Unreadable | Neither model marked the field `unreadable` |
| Required fields | Vendor name, invoice number, invoice date, currency and total are `found` |
| Ambiguous format | Every value converted with certainty |
| Line math | Quantity × unit price = line amount (± 0.01) |
| Line sum | Sum of line amounts = subtotal (± 0.01) |
| Tax math | Subtotal × rate = tax amount (± 0.01), when a rate is printed |
| Total | Subtotal + all taxes = total (± 0.01) |
| Dates | Due date on or after invoice date; invoice date not in the future |
| Currency match | Symbols on the amounts agree with the currency code (€ with EUR) |

A check runs only when its inputs exist. Nordlicht has no line items, so the line checks do not run.

**Expected on the samples:** all three approved, with every field `high`.

## Human review

Every result is saved to one of two folders: `outputs/approved/` or `outputs/needs_review/`. The review folder is the finance team's work queue, and a small command, `invoiceai review`, works through it.

1. **Show** each flagged invoice one at a time: its issues, the raw text, and both models' readings side by side.
2. **Decide** for each low field: take Sonnet's reading, take Haiku's reading, or type the correct value.
3. **Approve.** When every issue is resolved, the invoice gets `status: approved` and `reviewed: true`, and moves to `outputs/approved/`.
4. **Record.** Every correction is appended to `outputs/corrections.jsonl`: the file, the field, both model readings and the human's value.

The corrections log is the start of a feedback loop: it shows which fields and which model fail most, and it is labeled data for improving the models later.

## Error handling and scope

**Any failure goes to review, never silently to approved.**

- API error or timeout: retried up to 3 times. This is a network retry, not a request to fix the answer. Still failing: `needs_review`.
- Only one model answered: nothing to compare, so `needs_review`.
- Reply does not match the schema: `needs_review`, raw reply saved.
- File cannot be opened: `needs_review` with the error as the issue; the rest of the batch continues.

**In scope for Phase 1:** the pipeline, unit tests for the core, outputs for the 3 samples.

**Out of scope for Phase 1:** evaluation and datasets (Phase 2); baselines B, C and E (Phase 2); OCR; retry or repair loops; a tax-plausibility check (needs the vendor's country); multi-page handling beyond sending all pages in one call; a review UI.

## Project layout

```
InvoiceAI/
│
├── invoiceai/                    the package
│   ├── models.py                 the schema: Invoice, Field, Tax, LineItem, Issue, Meta
│   ├── ports.py                  interfaces: Loader, Reader, Writer, Check
│   ├── pipeline.py               Pipeline.run() + build_pipeline(config)
│   ├── cli.py                    commands: `invoiceai run`, `invoiceai review`
│   │
│   ├── core/                     pure Python: no files, no API calls
│   │   ├── normalize.py          raw text → typed values
│   │   ├── compare.py            reading A vs reading B
│   │   ├── decide.py             confidence, issues, status
│   │   └── checks/
│   │       ├── fields.py         unreadable, required fields, ambiguous format
│   │       ├── arithmetic.py     line math, line sum, tax math, total
│   │       ├── dates.py          due ≥ invoice date, not in the future
│   │       └── consistency.py    currency symbol vs code
│   │
│   ├── adapters/                 everything that touches the outside world
│   │   ├── loaders.py            PdfLoader, ImageLoader
│   │   ├── claude_reader.py      ClaudeReader (Sonnet / Haiku)
│   │   └── json_writer.py        writes to approved/ or needs_review/
│   │
│   ├── review/
│   │   └── session.py            the human review step + corrections.jsonl
│   │
│   └── prompts/
│       └── extract.md            the global prompt
│
├── tests/                        mirrors the package; no API calls
│   ├── core/  adapters/  review/
│   └── fakes.py                  fake readers for testing the pipeline
│
├── samples/                      the 3 invoices
├── outputs/
│   ├── approved/
│   ├── needs_review/
│   └── corrections.jsonl
│
├── eval/                         Phase 2
├── docs/
│   ├── design.md                 this document
│   └── decisions.md              the decision log
│
├── config.yaml                   which models, which checks
├── pyproject.toml
├── .env.example                  ANTHROPIC_API_KEY=
└── README.md
```

`core/` never imports from `adapters/`. Anything that touches files or APIs lives in `adapters/`, so the core can be tested with no setup.

## Implementation plan

The build order is inside-out: the pure core first, with unit tests and no API calls, then the adapters, then the wiring. Each commit is small, does one thing, and leaves the test suite green, so it can be reviewed on its own.

| # | Commit | Contents |
| --- | --- | --- |
| 1 | Project skeleton | `pyproject.toml`, `.gitignore`, `.env.example`, `config.yaml`, empty package, `samples/`, `docs/design.md`, `docs/decisions.md` |
| 2 | Schema and ports | `models.py`: Field, State, Confidence, Invoice, Tax, LineItem, Issue, Meta, with field descriptions. `ports.py`: Loader, Reader, Writer, Check interfaces |
| 3 | Normalization | `core/normalize.py`: amounts, percents, dates, currency, text comparison keys, ambiguity detection |
| 4 | Compare | `core/compare.py`: field-by-field and row-by-row comparison of two readings |
| 5 | Checks | `core/checks/`: unreadable, required fields, ambiguous format, line math, line sum, tax math, total, dates, currency match |
| 6 | Decide | `core/decide.py`: confidence per field, issues list, status |
| 7 | Loaders | `adapters/loaders.py`: PdfLoader (pypdfium2, 200 DPI), ImageLoader, choice by file extension |
| 8 | Readers | `adapters/vlm.py` (shared prompt, schema, reply parsing, cost), `adapters/claude_reader.py`, `adapters/ollama_reader.py`, `prompts/extract.md`: structured output, network retries, latency, tokens and cost |
| 9 | Pipeline and CLI | `pipeline.py` (`build_pipeline(config)`, parallel reader and checker), `adapters/json_writer.py` (approved and needs_review folders), `cli.py` (`invoiceai run`) |
| 10 | Sample outputs | Run on the 3 samples; commit `outputs/` |
| 11 | Human review | `invoiceai review`: shows issues and both readings, accepts a choice or a typed value, moves the file, appends to `corrections.jsonl` |
| 12 | README | How to run, approach, schema summary, results, limitations, next steps, AI tools used |

Phase 2 (evaluation, datasets and baselines) follows as its own series of commits.
