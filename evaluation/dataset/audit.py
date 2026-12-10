"""The human audit of the silver set: a person checks a random 25% of the invoices by eye.

For each sampled invoice the file opens in the default viewer and its answer key
is shown in the terminal. The person checks that the picture matches the key,
looks like a real invoice, and shows the planted mistake if any; then accepts or
rejects, with an optional note. Every decision is appended to audit.jsonl.

Rounds: round 1 samples with a fixed seed, so anyone can see which invoices were
checked. An unfinished round is resumed. After a reject, the cause is fixed and
the next round samples a new 25%.

    invoiceai-eval dataset audit
"""

import json
import random
import webbrowser
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from evaluation.answer_key import AnswerKey, load_key
from evaluation.dataset.spec import Spec

SILVER = Path("datasets/silver")
SHARE = 0.25  # of the silver set, audited by hand each round
LOG = "audit.jsonl"


def sample_size(total: int) -> int:
    return round(total * SHARE)


def sample(files: list[str], round_number: int) -> list[str]:
    """The files audited in one round: the same for the same round, different for the next."""
    rng = random.Random(f"audit-round-{round_number}")
    return sorted(rng.sample(sorted(files), sample_size(len(files))))


def read_log(silver: Path) -> list[dict]:
    path = silver / LOG
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def describe(spec: Spec, key: AnswerKey) -> list[str]:
    """The answer key and what to look for, as lines for the terminal."""
    p = spec.presentation
    lines = [
        f"{spec.case_id}  {spec.title}   expected: {key.expected_status.value}",
        f"planted: {spec.planted}" if spec.planted else "planted: nothing (should be a clean invoice)",
        f"printed with: template {p.template}, numbers {p.number_format}, dates {p.date_format}, "
        f"symbol '{p.amount_symbol.strip()}', currency label {p.currency_label}"
        + (f", labels {p.labels}" if p.labels else "")
        + (", totals on top" if p.totals_on_top else "")
        + (f", {p.pages} pages" if p.pages > 1 else ""),
        "",
        f"  Vendor          {key.vendor_name}",
        f"  Invoice number  {key.invoice_number}",
        f"  Invoice date    {key.invoice_date}",
        f"  Due date        {key.due_date}",
        f"  Currency        {key.currency}",
        f"  Subtotal        {key.subtotal}",
    ]
    lines += [f"  Tax             {tax.label} {tax.rate}%  {tax.amount}" for tax in key.taxes]
    lines.append(f"  Total           {key.total}")
    lines.append(f"  Line items      {len(key.line_items)}")
    lines += [
        f"    {line.item_code or '-':10} {line.description[:44]:44} {line.quantity} x {line.unit_price} = {line.amount}"
        for line in key.line_items
    ]
    return lines


def open_in_viewer(path: Path) -> None:
    """Open the file with the system's default app (a PDF viewer or image viewer)."""
    webbrowser.open(path.resolve().as_uri())


class Audit:
    """`ask` reads one answer, `say` prints one line, `open_file` shows an invoice; tests pass scripted versions."""

    def __init__(
        self,
        silver: Path = SILVER,
        ask: Callable[[str], str] = input,
        say: Callable[[str], None] = print,
        open_file: Callable[[Path], None] = open_in_viewer,
    ):
        self.silver = Path(silver)
        self.ask = ask
        self.say = say
        self.open_file = open_file

    def run(self) -> None:
        """Audit the current round: resume it if unfinished, otherwise start the next one."""
        files = sorted(path.name.removesuffix(".json") for path in (self.silver / "keys").glob("*.json"))
        round_number, todo = self.current_round(files)
        self.say(f"Audit round {round_number}: {len(todo)} of {sample_size(len(files))} invoices left to check.")
        for number, name in enumerate(todo, 1):
            self.say(f"\n=== {name}  ({number} of {len(todo)}) ===")
            try:
                self.audit_file(round_number, name)
            except EOFError:  # Ctrl-D: stop; the round resumes next time
                self.say("\nStopped. Run the audit again to finish this round.")
                return
        decisions = [entry for entry in read_log(self.silver) if entry["round"] == round_number]
        rejected = [entry["file"] for entry in decisions if entry["decision"] == "reject"]
        self.say(f"\nRound {round_number} done: {len(decisions) - len(rejected)} accepted, {len(rejected)} rejected.")
        if rejected:
            self.say("Fix the cause of each reject, then run the audit again for a new sample.")

    def current_round(self, files: list[str]) -> tuple[int, list[str]]:
        """The round to work on and its files not yet decided."""
        log = read_log(self.silver)
        if not log:
            return 1, sample(files, 1)
        latest = max(entry["round"] for entry in log)
        done = {entry["file"] for entry in log if entry["round"] == latest}
        todo = [name for name in sample(files, latest) if name not in done]
        if todo:
            return latest, todo
        return latest + 1, sample(files, latest + 1)

    def audit_file(self, round_number: int, name: str) -> None:
        """Show one invoice and its key, ask for the decision, and log it."""
        key = load_key(self.silver / "keys" / f"{name}.json")
        spec = Spec.model_validate_json((self.silver / "specs" / f"{Path(name).stem}.json").read_text(encoding="utf-8"))
        self.open_file(self.silver / "files" / name)
        for line in describe(spec, key):
            self.say(line)
        decision = self._choose()
        note = self.ask("  Note (optional)> ").strip()
        entry = {
            "round": round_number,
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "file": name,
            "decision": decision,
            "note": note,
        }
        with open(self.silver / LOG, "a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def _choose(self) -> str:
        """Return "accept" or "reject". Asks again on any other answer."""
        while True:
            answer = self.ask("  [a] accept, [r] reject> ").strip().lower()
            if answer in ("a", "r"):
                return "accept" if answer == "a" else "reject"
            self.say("  Please type a or r.")
