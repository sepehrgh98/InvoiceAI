"""The report: from the saved runs to results/report.md. Pure computation from files, no API calls.

For every setup found in results/runs/ and every invoice of every run:

    <setup> (both models)   the saved final output, scored against its key
    <model> alone           that model's logged reading replayed in single-reader mode (ablation.py)
    component               that model's own reading, normalized and scored (accuracy only)

A setup with only one model (e.g. local-qwen) gives one row, "<model> solo run": it is
run on dev only, to measure how fast a local model is without a second one sharing the GPU.

Four parts, as in the design: summary, per-field accuracy, error list, dataset notes.

    invoiceai-eval report --split test
"""

import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

from evaluation.ablation import load_readings, replay
from evaluation.answer_key import load_key
from evaluation.dataset.audit import read_log
from evaluation.metrics import METRICS, Measured, field_metrics, line_metrics, summarize
from evaluation.run import GOLDEN, OUTPUT_FOLDERS, RESULTS, SILVER
from evaluation.score import DocumentScore, FieldScore, Outcome, score_document, score_reading
from invoiceai.core.checks import CHECKS
from invoiceai.models import Invoice, Issue, State

FIRST = "reference"  # the pipeline as built: listed first
REPORT = Path("results/report.md")
DEV_REPORT = Path("results/report-dev.md")  # the dev split, kept apart from the test report
DATASETS = {"dev": ("silver-dev",), "test": ("golden", "silver-test")}
TITLES = {"golden": "Golden (real invoices)", "silver-dev": "Silver dev", "silver-test": "Silver test"}
CAVEATS = (
    "The numbers are small: one miss out of 18 golden invoices is already 6%. Results show direction, not precise rates.",
    "Silver invoices are clean renders whose content was written by a model (OpenAI gpt-6.2-sol); they may be easier than "
    "real invoices, so golden is reported separately. 19 of the 40 silver invoices share the invoice date 2026-07-22.",
    "The golden labels and the silver dev set were seen while building, so they are not fully blind.",
    "Decision 43 (one mark before three digits means thousands) was made after the first test run: silver A05 and "
    "B07 were rerun with it, and B07, planted to test the old rule, is expected approved since then.",
    "The 'alone' rows replay a two-model run's own readings in single-reader mode: same readings, no second model.",
    "Local models share one GPU: in a two-model local run each reading is slowed by the other, so the 'alone' latency "
    "of local models is too high. The solo runs on silver dev measure their real speed.",
)


@dataclass(frozen=True)
class Item:
    """One invoice in one run of one row."""

    file: str
    run: int
    measured: Measured
    issues: list[Issue]


@dataclass
class DatasetResult:
    name: str
    runs: int = 0
    rows: dict[str, list[list[Item]]] = field(default_factory=dict)  # row -> runs -> invoices
    finals: list[str] = field(default_factory=list)  # rows that are a two-model setup's final output
    readings: dict[str, list[DocumentScore]] = field(default_factory=dict)  # model -> component scores, all runs
    commits: set[str] = field(default_factory=set)


# --- Loading and scoring ---------------------------------------------------------------


def setups_in(results: Path) -> list[str]:
    names = sorted(path.name for path in results.iterdir() if path.is_dir()) if results.is_dir() else []
    return sorted(names, key=lambda name: name != FIRST)


def evaluate_dataset(name: str, results: Path = RESULTS, golden: Path = GOLDEN, silver: Path = SILVER) -> DatasetResult:
    """Score every run of every setup on one dataset: final outputs, replayed single models, and each reading."""
    result = DatasetResult(name)
    for setup in setups_in(results):
        run_dirs = sorted((results / setup / name).glob("run*"), key=lambda path: int(path.name[3:]))
        for number, run_dir in enumerate(run_dirs, start=1):
            result.runs = max(result.runs, number)
            for row, items in _score_run(run_dir, number, result, (golden if name == "golden" else silver) / "keys").items():
                result.rows.setdefault(row, []).append(items)
    return result


def _score_run(run_dir: Path, number: int, result: DatasetResult, keys: Path) -> dict[str, list[Item]]:
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    result.commits.add(manifest["git_commit"])
    config = manifest["config"]
    checks = [CHECKS[check]() for check in config["checks"]]
    readings = load_readings(run_dir / "readings.jsonl")
    pair = "checker" in config
    final = f"{manifest['setup']} (both models)" if pair else f"{config['reader']['model']} solo run"
    if pair and final not in result.finals:
        result.finals.append(final)
    rows: dict[str, list[Item]] = defaultdict(list)
    for path in sorted(p for folder in OUTPUT_FOLDERS for p in (run_dir / folder).glob("*.json")):
        file = path.name.removesuffix(".json")
        key = load_key(keys / f"{file}.json")
        output = Invoice.model_validate_json(path.read_text(encoding="utf-8"))
        rows[final].append(Item(file, number, Measured(score_document(output, key), output.meta.cost_usd, output.meta.latency_ms), output.issues))
        if not pair:
            continue
        for model, reading in readings.get(file, {}).items():
            alone = replay(model, reading, checks)
            answered = isinstance(reading, Invoice)
            cost = reading.meta.cost_usd if answered else Decimal("0")
            latency = reading.meta.latency_ms if answered else 0
            rows[f"{model} alone"].append(Item(file, number, Measured(score_document(alone, key), cost, latency), alone.issues))
            result.readings.setdefault(model, []).append(score_reading(reading if answered else alone, key))
    return rows


# --- Formatting --------------------------------------------------------------------------


def show(metric: str, value: float | None) -> str:
    if value is None:
        return "–"
    if metric == "cost":
        return f"${value:.4f}"
    if metric == "latency":
        return f"{value:.1f}"
    return f"{value:.1%}"


def show_runs(metric: str, values: list[float | None]) -> str:
    """One run: its value. Several runs: the mean, and the min–max range when they differ."""
    known = [value for value in values if value is not None]
    if not known:
        return "–"
    mean = sum(known) / len(known)
    if len(values) == 1 or min(known) == max(known):
        return show(metric, mean)
    return f"{show(metric, mean)} ({show(metric, min(known))}–{show(metric, max(known))})"


def field_group(path: str) -> str:
    """"line_items[2].amount" -> "line_items.amount"."""
    return re.sub(r"\[\d+\]", "", path)


def show_value(value: object) -> str:
    return "missing" if value is None else str(value)


def show_actual(score: FieldScore) -> str:
    actual = score.actual
    if actual is None:
        return "no such row"
    if actual.value is not None:
        return str(actual.value)
    if actual.state is State.FOUND:
        return f"'{actual.raw}' (no value)"
    return actual.state.value


def reasons(issues: list[Issue], path: str | None = None) -> str:
    """The pipeline's own reasons: for one field (or the list it belongs to), or all of them."""
    chosen = [issue for issue in issues if path is None or path == issue.field or path.startswith(issue.field + "[")]
    return " / ".join(issue.reason for issue in chosen) or "no check flagged it"


def table(header: list[str], rows: list[list[str]]) -> list[str]:
    cells = lambda row: "| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |"
    return [cells(header), "| " + " | ".join("---" for _ in header) + " |"] + [cells(row) for row in rows]


# --- The four parts --------------------------------------------------------------------------


def summary_section(results: list[DatasetResult]) -> list[str]:
    lines = ["## 1. Summary", ""]
    for result in results:
        invoices = max(len(items) for runs in result.rows.values() for items in runs)
        lines += [f"### {TITLES[result.name]}: {invoices} invoices × {result.runs} run{'s' if result.runs > 1 else ''}", ""]
        header = ["Row"] + [title for _, title in METRICS]
        rows = []
        for row, runs in result.rows.items():
            per_run = [summarize([item.measured for item in items]) for items in runs]
            rows.append([row] + [show_runs(metric, [values[metric] for values in per_run]) for metric, _ in METRICS])
        lines += table(header, rows) + [""]
        component = []
        for model, scores in result.readings.items():
            values = field_metrics(scores) | line_metrics(scores)
            component.append([model, show("field_accuracy", values["field_accuracy"]), show("line_f1", values["line_f1"])])
        if component:
            lines += ["Each model's own reading (component eval, all runs together):", ""]
            lines += table(["Model", "Field accuracy", "Line-item F1"], component) + [""]
    return lines


def field_section(results: list[DatasetResult]) -> list[str]:
    lines = ["## 2. Per-field accuracy", "", "Share of fields right. '(both models)' is a setup's final output; the other columns are each model's own reading.", ""]
    for result in results:
        columns = {final: [item.measured.score for items in result.rows[final] for item in items] for final in result.finals}
        columns |= {f"{model} reading": scores for model, scores in result.readings.items()}
        counts: dict[str, dict[str, list[int]]] = {name: defaultdict(lambda: [0, 0]) for name in columns}
        for name, scores in columns.items():
            for score in scores:
                for item in score.fields:
                    tally = counts[name][field_group(item.path)]
                    tally[0] += item.outcome is Outcome.RIGHT
                    tally[1] += 1
        groups = sorted({group for tallies in counts.values() for group in tallies}, key=_field_order)
        rows = [[group] + [show("field_accuracy", _share(counts[name].get(group))) for name in columns] for group in groups]
        lines += [f"### {TITLES[result.name]}", ""] + table(["Field"] + list(columns), rows) + [""]
    return lines


def error_section(results: list[DatasetResult]) -> list[str]:
    lines = ["## 3. Error list", "", "Every wrong field, every invoice approved although it needed a human, and every false alarm.", ""]
    for result in results:
        rows = []
        for row, runs in result.rows.items():
            for items in runs:
                for item in items:
                    score = item.measured.score
                    if score.approved_but_wrong:
                        rows.append([row, str(item.run), item.file, "(invoice)", score.expected_status.value, "approved", "approved but needed a human"])
                    elif score.flagged and not score.positive:
                        rows.append([row, str(item.run), item.file, "(invoice)", "approved", "needs_review", "false alarm: " + reasons(item.issues)])
                    for wrong in (f for f in score.fields if f.outcome is Outcome.WRONG):
                        rows.append([row, str(item.run), item.file, wrong.path, show_value(wrong.expected), show_actual(wrong), reasons(item.issues, wrong.path)])
        lines += [f"### {TITLES[result.name]}", ""]
        lines += table(["Row", "Run", "Invoice", "Field", "Expected", "Actual", "Reason"], rows) if rows else ["No errors."]
        lines.append("")
    return lines


def solo_section(dev: DatasetResult) -> list[str]:
    """Local models measured alone on silver dev: their real speed, without a second model sharing the GPU."""
    solo = {row: runs for row, runs in dev.rows.items() if row.endswith("solo run")}
    if not solo:
        return []
    rows = [[row, show("latency", summarize([item.measured for items in runs for item in items])["latency"])] for row, runs in solo.items()]
    lines = ["### Speed of each model run alone (silver dev)", ""]
    return lines + table(["Run", "s / invoice"], rows) + [""]


def notes_section(results: list[DatasetResult], golden: Path = GOLDEN, silver: Path = SILVER) -> list[str]:
    lines = ["## 4. Dataset notes", ""]
    golden_keys = [load_key(path) for path in (golden / "keys").glob("*.json")]
    damaged = sum(key.note.startswith("damage") for key in golden_keys)
    tampered = sum(key.note.startswith("tampered") for key in golden_keys)
    lines.append(f"- **Golden:** {len(golden_keys)} invoices: {len(golden_keys) - damaged - tampered} real samples, "
                 f"{damaged} damaged copies (blur, tilt, noise, low resolution), {tampered} broken copies (one printed number changed). "
                 "Keys written by hand.")
    frozen = json.loads((silver / "split.json").read_text(encoding="utf-8"))
    lines.append(f"- **Silver:** {len(frozen['dev']) + len(frozen['test'])} generated invoices (25 tricky but correct, 15 with one planted mistake; B07 re-labelled correct by decision 43), "
                 f"split {len(frozen['dev'])} dev / {len(frozen['test'])} test. Keys exact by construction.")
    generation = read_log_lines(silver / "generation.jsonl")
    if generation:
        retried = sorted({entry["case"] for entry in generation if not entry["ok"]})
        cost = sum(Decimal(entry["cost_usd"]) for entry in generation)
        lines.append(f"- **Generation:** {len(generation)} calls to {generation[0]['model']} for {len({e['case'] for e in generation})} specs, "
                     f"{len(retried)} regenerated after failing validation ({', '.join(retried) or 'none'}), ${cost:.2f}.")
    audit = read_log(silver)
    if audit:
        last = max(entry["round"] for entry in audit)
        rejected = sum(entry["decision"] == "reject" for entry in audit)
        lines.append(f"- **Audit:** {len(audit)} decisions by hand over {last} round(s), {rejected} rejected; "
                     f"the set was frozen after round {frozen['audit_round']}.")
    commits = sorted({commit for result in results for commit in result.commits})
    lines.append(f"- **Runs made from code at:** {', '.join(commits)}.")
    lines += ["", "**Caveats**", ""] + [f"- {caveat}" for caveat in CAVEATS] + [""]
    return lines


def read_log_lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_report(split: str, results: Path = RESULTS, golden: Path = GOLDEN, silver: Path = SILVER) -> str:
    """The whole report as Markdown."""
    datasets = [evaluate_dataset(name, results, golden, silver) for name in DATASETS[split]]
    datasets = [result for result in datasets if result.runs]
    ran = [setup for setup in setups_in(results) if any((results / setup / name).is_dir() for name in DATASETS[split])]
    lines = [
        "# InvoiceAI evaluation report",
        "",
        f"Split: **{split}**. Setups: **{', '.join(ran) or 'none'}**. "
        f"Generated {date.today().isoformat()} from `results/runs/` by `invoiceai-eval report`.",
        "",
        "Rows: **<setup> (both models)** is a setup as built: two models read in parallel and are compared field by field "
        "(**reference** is Sonnet + Haiku, the pipeline as delivered). **<model> alone** replays that model's own readings "
        "from the same run in single-reader mode (same readings, no second model, no extra call). "
        "**<model> solo run** is a real run with that model alone (dev only, to measure speed). "
        "A field is right, wrong, or sent to a human (left empty on purpose; not counted as wrong). "
        "Golden values are the mean over its runs, with the min–max range when the runs differ.",
        "",
    ]
    if not datasets:
        return "\n".join(lines + ["No runs found.", ""])
    lines += summary_section(datasets)
    if split == "test":
        lines += solo_section(evaluate_dataset("silver-dev", results, golden, silver))
    lines += field_section(datasets) + error_section(datasets) + notes_section(datasets, golden, silver)
    return "\n".join(lines)


def _share(tally: list[int] | None) -> float | None:
    return tally[0] / tally[1] if tally and tally[1] else None


def _field_order(group: str) -> tuple[int, str]:
    order = ("vendor_name", "invoice_number", "invoice_date", "due_date", "currency", "subtotal", "taxes", "total", "line_items")
    head = group.split(".")[0]
    return (order.index(head) if head in order else len(order), group)
