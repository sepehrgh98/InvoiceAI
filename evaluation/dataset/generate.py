"""Generate the silver specs: an OpenAI model writes each invoice's content, code validates it.

The generator is from a different model family (OpenAI) than the readers being
tested (Claude), so the readers are never tested on data written by their own
family. A spec that fails validation is regenerated, with the errors shown to the
model, at most MAX_ATTEMPTS times. Every attempt is logged with its cost.

    python -m evaluation.dataset.generate                  all cases without a spec yet
    python -m evaluation.dataset.generate --only A05 B03   these cases
    python -m evaluation.dataset.generate --force          overwrite existing specs
"""

import argparse
import json
import sys
from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import openai
from dotenv import load_dotenv
from pydantic import ValidationError

from evaluation.dataset.cases import BUSINESSES, CASES, PLANTED, Case
from evaluation.dataset.spec import Content, Presentation, Spec
from evaluation.dataset.validate import validate

MODEL = "gpt-6.2-sol"  # check the exact id in your OpenAI account
# USD per million tokens (input, output). From third-party price trackers, Dec 2026: check the official page.
PRICES = {"gpt-6.2-sol": (Decimal("2.00"), Decimal("10.00"))}
MAX_ATTEMPTS = 3
MAX_OUTPUT_TOKENS = 16000
SILVER = Path("datasets/silver")
PROMPT = (Path(__file__).parent / "prompts" / "spec.md").read_text(encoding="utf-8")
SCHEMA = Content.model_json_schema()
MILLION = Decimal(1_000_000)


class GenerationFailed(Exception):
    """No valid spec after MAX_ATTEMPTS. Holds the last errors."""

    def __init__(self, case_id: str, errors: list[str]):
        super().__init__(f"{case_id}: no valid spec after {MAX_ATTEMPTS} attempts: {'; '.join(errors)}")
        self.errors = errors


def case_message(case: Case, presentation: Presentation, business: str) -> str:
    """The user message for one case: the vendor's business, what to write, row counts, and the planted mistake if any."""
    lines = [
        f"Case {case.case_id}: {case.title}.",
        f"The vendor's business: {business}.",
        f"Currency: {case.currency}.",
        f"Line items: {case.line_rows[0]} to {case.line_rows[1]} rows.",
        f"Tax rows: {case.tax_rows[0]} to {case.tax_rows[1]}.",
    ]
    if case.due_date == "printed":
        lines.append("A due date is printed.")
    if case.due_date == "absent":
        lines.append("No due date: set due_date to null.")
    if presentation.quantity_unit:
        lines.append(f"Quantities are counted in {presentation.quantity_unit}.")
    if case.brief:
        lines.append(case.brief)
    if case.planted:
        lines.append(f"Planted mistake: {PLANTED[case.planted].instruction}")
    return "\n".join(lines)


def build_spec(case: Case, presentation: Presentation, content: Content) -> Spec:
    """Join the case (code) and the content (LLM) into one spec."""
    note = f"silver {case.case_id}: {case.title}" + (f" (planted: {case.planted})" if case.planted else "")
    return Spec(
        case_id=case.case_id,
        kind=case.kind,
        title=case.title,
        planted=case.planted,
        expected_status=case.expected_status,
        note=note,
        currency=case.currency,
        presentation=presentation,
        content=content,
    )


def generate_spec(case: Case, index: int, client, model: str = MODEL, log: Callable[[dict], None] = lambda entry: None) -> Spec:
    """Ask the model for one case's content until it validates. Raises GenerationFailed after MAX_ATTEMPTS."""
    presentation = case.build_presentation(index)
    business = BUSINESSES[index % len(BUSINESSES)]
    messages: list[dict] = [{"role": "user", "content": case_message(case, presentation, business)}]
    errors: list[str] = []

    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = client.responses.create(
            model=model,
            instructions=PROMPT,
            input=messages,
            text={"format": {"type": "json_schema", "name": "invoice_content", "schema": SCHEMA, "strict": True}},
            max_output_tokens=MAX_OUTPUT_TOKENS,
        )
        text = response.output_text
        errors = _check_reply(case, presentation, response, text)
        log(_log_entry(case, attempt, model, response, errors))
        if not errors:
            return build_spec(case, presentation, Content.model_validate_json(text))
        messages += [
            {"role": "assistant", "content": text or "(no reply)"},
            {"role": "user", "content": "Your content failed these checks:\n- " + "\n- ".join(errors) + "\nWrite the whole content again, corrected."},
        ]

    raise GenerationFailed(case.case_id, errors)


def run(cases: list[Case], client, silver: Path = SILVER, model: str = MODEL, force: bool = False) -> dict:
    """Generate and save a spec for each case. Returns counts and cost for the summary."""
    (silver / "specs").mkdir(parents=True, exist_ok=True)
    summary = {"generated": 0, "skipped": 0, "failed": [], "attempts": 0, "cost_usd": Decimal("0")}

    def log(entry: dict) -> None:
        summary["attempts"] += 1
        summary["cost_usd"] += Decimal(entry["cost_usd"])
        with open(silver / "generation.jsonl", "a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    for case in cases:
        path = silver / "specs" / f"{case.case_id}.json"
        if path.exists() and not force:
            summary["skipped"] += 1
            continue
        try:
            spec = generate_spec(case, CASES.index(case), client, model, log)
        except (GenerationFailed, openai.OpenAIError) as error:  # report it, and go on with the other cases
            summary["failed"].append(f"{case.case_id}: {error}")
            continue
        path.write_text(spec.model_dump_json(indent=2) + "\n", encoding="utf-8")
        summary["generated"] += 1
    return summary


def _check_reply(case: Case, presentation: Presentation, response, text: str) -> list[str]:
    """The reasons to reject one reply: cut off, not the schema, or failed validation."""
    if response.status != "completed":
        return [f"the reply was not completed (status: {response.status})"]
    try:
        content = Content.model_validate_json(text)
    except ValidationError as error:
        return [f"the reply does not match the schema ({error.error_count()} errors)"]
    return validate(build_spec(case, presentation, content), case)


def _log_entry(case: Case, attempt: int, model: str, response, errors: list[str]) -> dict:
    """One line of generation.jsonl."""
    usage = response.usage
    input_price, output_price = PRICES.get(model, (Decimal("0"), Decimal("0")))  # unknown model: cost not counted
    cost = (usage.input_tokens * input_price + usage.output_tokens * output_price) / MILLION
    return {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "case": case.case_id,
        "attempt": attempt,
        "model": model,
        "ok": not errors,
        "errors": errors,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cost_usd": str(cost),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the silver invoice specs with an OpenAI model.")
    parser.add_argument("--only", nargs="+", metavar="CASE", help="Case ids to generate, e.g. A05 B03.")
    parser.add_argument("--force", action="store_true", help="Overwrite specs that already exist.")
    parser.add_argument("--model", default=MODEL, help=f"OpenAI model id (default: {MODEL}).")
    args = parser.parse_args(argv)

    cases = CASES if not args.only else [case for case in CASES if case.case_id in args.only]
    load_dotenv()  # OPENAI_API_KEY from .env
    summary = run(cases, openai.OpenAI(), model=args.model, force=args.force)

    print(f"generated {summary['generated']}, skipped {summary['skipped']} (already there), failed {len(summary['failed'])}")
    print(f"{summary['attempts']} calls, ${summary['cost_usd']:.2f}")
    for failure in summary["failed"]:
        print(f"  FAILED {failure}")
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
