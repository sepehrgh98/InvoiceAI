"""Command line for the evaluation: `invoiceai-eval run`, `... report`, `... dataset audit` and `... dataset freeze`.

A separate entry point from `invoiceai`, so the main package never imports the
evaluation package.
"""

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

from evaluation.dataset.audit import SILVER, Audit
from evaluation.dataset.freeze import NotReady, freeze
from evaluation.report import DEV_REPORT, REPORT, build_report
from evaluation.run import SetupError, jobs_for, load_setup, preflight, run_setup, setup_names


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="invoiceai-eval", description="Evaluation of InvoiceAI.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Run setups over a split and save the raw outputs in results/runs/.")
    run.add_argument("--split", choices=["dev", "test"], required=True, help="dev: silver dev; test: golden x3 + silver test.")
    run.add_argument("--setups", nargs="+", required=True, metavar="SETUP", help=f"Which setups: {', '.join(setup_names())}.")
    report = commands.add_parser("report", help=f"Score the saved runs and write {REPORT} (dev: {DEV_REPORT}). No API calls.")
    report.add_argument("--split", choices=["dev", "test"], required=True, help="Which runs to report on.")
    dataset = commands.add_parser("dataset", help="Work on the evaluation datasets.").add_subparsers(dest="action", required=True)
    audit = dataset.add_parser("audit", help="Check a random 25%% of the silver set by eye.")
    audit.add_argument("--silver", type=Path, default=SILVER, help=f"Silver folder (default: {SILVER}).")
    lock = dataset.add_parser("freeze", help="After a passed audit: split into dev/test and fingerprint every file.")
    lock.add_argument("--silver", type=Path, default=SILVER, help=f"Silver folder (default: {SILVER}).")
    args = parser.parse_args(argv)

    if args.command == "run":
        return run_command(args.split, args.setups)
    if args.command == "report":
        return report_command(args.split)
    if args.action == "audit":
        Audit(args.silver).run()
        return 0
    try:
        frozen = freeze(args.silver)
    except NotReady as reason:
        print(f"Not frozen: {reason}")
        return 1
    print(f"Frozen after audit round {frozen['audit_round']}: {len(frozen['dev'])} dev, {len(frozen['test'])} test.")
    return 0


def run_command(split: str, names: list[str]) -> int:
    """Check every setup first, so nothing is spent if one of them cannot run; then run them in order."""
    load_dotenv()  # ANTHROPIC_API_KEY from .env
    try:
        configs = {name: load_setup(name) for name in names}
        for config in configs.values():
            preflight(config)
    except SetupError as reason:
        print(f"Not started: {reason}")
        return 1
    jobs = jobs_for(split)
    for name, config in configs.items():
        processed = run_setup(name, config, jobs)
        print(f"{name}: {processed} invoices processed.")
    return 0


def report_command(split: str, path: Path | None = None) -> int:
    path = path or (REPORT if split == "test" else DEV_REPORT)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_report(split), encoding="utf-8")
    print(f"Report written to {path}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
