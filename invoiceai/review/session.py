"""The human review step: work through outputs/needs_review/ one invoice at a time.

For every low field the person takes one model's reading or types the value.
When everything is decided the invoice is approved, marked reviewed and moved
to outputs/approved/; every decision is appended to outputs/corrections.jsonl.
"""

import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from invoiceai.adapters.json_writer import READINGS_LOG
from invoiceai.core.checks.fields import explain_unclear
from invoiceai.core.normalize import normalize_invoice
from invoiceai.models import Confidence, Field, Invoice, State, Status
from invoiceai.ports import Check

CORRECTIONS_LOG = "corrections.jsonl"
LISTS = ("taxes", "line_items")


class Skip(Exception):
    """The person chose to leave this invoice in the queue."""


class ReviewSession:
    """`ask` reads one answer and `say` prints one line; tests pass scripted versions."""

    def __init__(
        self,
        output_dir: Path,
        checks: list[Check],
        ask: Callable[[str], str] = input,
        say: Callable[[str], None] = print,
    ):
        self.output_dir = Path(output_dir)
        self.checks = checks
        self.ask = ask
        self.say = say

    def run(self) -> None:
        """Review every invoice in the queue, in name order."""
        queue = sorted((self.output_dir / "needs_review").glob("*.json"))
        if not queue:
            self.say("Nothing to review.")
            return
        for number, path in enumerate(queue, 1):
            self.say(f"\n=== {path.name.removesuffix('.json')}  ({number} of {len(queue)}) ===")
            try:
                self.review_file(path)
            except EOFError:  # Ctrl-D: stop, leaving the rest in the queue
                self.say("\nStopped.")
                return

    def review_file(self, path: Path) -> bool:
        """Review one invoice. Returns True if it was approved and moved."""
        invoice = Invoice.model_validate_json(path.read_text(encoding="utf-8"))
        source = path.name.removesuffix(".json")
        for issue in invoice.issues:
            self.say(f"Issue: {issue.field}: {issue.reason}")

        readings = [(model, normalize_invoice(r)) for model, r in self._latest_readings(source) if r is not None]
        if not readings:
            self.say("No readings to review: fix the file and run it again. Skipped.")
            return False

        corrections: list[dict] = []
        try:
            for name in LISTS:
                if any(issue.field == name for issue in invoice.issues):
                    corrections.append(self._decide_list(invoice, name, readings))
            for field_path, field in list(invoice.fields()):
                if field.confidence is Confidence.LOW:
                    corrections.append(self._decide_field(invoice, field_path, field, readings))
            if not self._checks_pass_or_confirmed(invoice):
                raise Skip
        except Skip:
            self.say("Skipped: the invoice stays in needs_review.")
            return False

        self._approve(invoice, path, source, corrections)
        return True

    # --- Decisions -----------------------------------------------------------

    def _decide_list(self, invoice: Invoice, name: str, readings: list) -> dict:
        """The models read different rows: take one model's whole list."""
        self.say(f"\n{name}")
        for number, (model, reading) in enumerate(readings, 1):
            self.say(f"  [{number}] {model}: {_describe_rows(getattr(reading, name))}")
        model, reading = readings[self._choose(len(readings), allow_typing=False) - 1]
        rows = getattr(reading, name).model_copy(deep=True)
        setattr(invoice, name, rows)
        for field_path, field in invoice.fields():
            if field_path.startswith(name + "["):
                field.confidence = Confidence.HIGH
        return _correction(name, readings, model, _describe_rows(rows))

    def _decide_field(self, invoice: Invoice, field_path: str, field: Field, readings: list) -> dict:
        """Take one model's reading of this field, or type the value."""
        self.say(f"\n{field_path}")
        options = [(model, dict(reading.fields()).get(field_path)) for model, reading in readings]
        for number, (model, option) in enumerate(options, 1):
            self.say(f"  [{number}] {model}: {_describe(option)}")
        choice = self._choose(len(options), allow_typing=True)
        while choice != "typed" and options[choice - 1][1] is None:
            self.say("  That reading has no such row.")
            choice = self._choose(len(options), allow_typing=True)

        if choice == "typed":
            self._type_value(invoice, field_path, field)
            chosen = "typed"
        else:
            chosen, option = options[choice - 1]
            field.raw, field.state, field.value = option.raw, option.state, option.value
        field.confidence = Confidence.HIGH
        return _correction(field_path, options, chosen, _describe(field))

    def _type_value(self, invoice: Invoice, field_path: str, field: Field) -> None:
        """Ask until the typed text converts with certainty, like a model's text would."""
        while True:
            field.raw, field.state = self.ask("  value> ").strip(), State.FOUND
            field.value = dict(normalize_invoice(invoice).fields())[field_path].value
            if field.value is not None:
                return
            self.say(f"  {explain_unclear(field_path, field.raw)} Try again.")

    def _choose(self, count: int, allow_typing: bool):
        """Return 1..count, "typed", or raise Skip. Asks again on any other answer."""
        hint = f"  [1-{count}] take a reading" + (", [t] type the value" if allow_typing else "") + ", [s] skip"
        while True:
            answer = self.ask(hint + "> ").strip().lower()
            if answer == "s":
                raise Skip
            if answer == "t" and allow_typing:
                return "typed"
            if answer.isdigit() and 1 <= int(answer) <= count:
                return int(answer)
            self.say("  Please choose one of the options.")

    def _checks_pass_or_confirmed(self, invoice: Invoice) -> bool:
        """Run the checks again on the person's choices; a failure needs an explicit yes."""
        problems = [issue for check in self.checks for issue in check.run(invoice)]
        if not problems:
            return True
        self.say("\nThe checks still find problems:")
        for issue in problems:
            self.say(f"  {issue.field}: {issue.reason}")
        while True:
            answer = self.ask("Approve anyway? [y/n]> ").strip().lower()
            if answer in ("y", "n"):
                return answer == "y"

    # --- Files -----------------------------------------------------------------

    def _approve(self, invoice: Invoice, path: Path, source: str, corrections: list[dict]) -> None:
        """Mark approved and reviewed, move to approved/, and record every decision."""
        invoice.status = Status.APPROVED
        invoice.reviewed = True
        target = self.output_dir / "approved" / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(invoice.model_dump_json(indent=2) + "\n", encoding="utf-8")
        path.unlink()

        time = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with open(self.output_dir / CORRECTIONS_LOG, "a", encoding="utf-8") as log:
            for correction in corrections:
                log.write(json.dumps({"time": time, "file": source, **correction}, ensure_ascii=False) + "\n")
        self.say(f"\nApproved and moved to {target}.")

    def _latest_readings(self, source: str) -> list[tuple[str, Invoice | None]]:
        """Each model's reading from the latest run of this file (None for a model that failed)."""
        log = self.output_dir / READINGS_LOG
        if not log.exists():
            return []
        entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        last_per_model = {entry["model"]: entry for entry in entries if entry["file"] == source}  # later lines win
        if not last_per_model:
            return []
        latest = max(entry["time"] for entry in last_per_model.values())  # drops a model no longer in use
        return [
            (model, Invoice.model_validate(entry["reading"]) if "reading" in entry else None)
            for model, entry in last_per_model.items()
            if entry["time"] == latest
        ]


def _describe(field: Field | None) -> str:
    if field is None:
        return "(no such row in this reading)"
    if field.state is State.FOUND:
        return field.raw or ""
    return field.state.value


def _describe_rows(rows) -> str:
    if rows.state is not State.FOUND:
        return rows.state.value
    return f"{len(rows.items)} row" + ("" if len(rows.items) == 1 else "s")


def _correction(field: str, options: list, chosen: str, result: str) -> dict:
    """One line of corrections.jsonl: what each model read and what the person decided."""
    if field in LISTS:
        readings = {model: _describe_rows(getattr(reading, field)) for model, reading in options}
    else:
        readings = {model: _describe(option) for model, option in options}
    return {"field": field, "readings": readings, "chosen": chosen, "result": result}
