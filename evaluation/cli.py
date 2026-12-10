"""Command line for the evaluation: `invoiceai-eval dataset audit` and `invoiceai-eval dataset freeze`.

A separate entry point from `invoiceai`, so the main package never imports the
evaluation package.
"""

import argparse
import sys
from pathlib import Path

from evaluation.dataset.audit import SILVER, Audit
from evaluation.dataset.freeze import NotReady, freeze


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="invoiceai-eval", description="Evaluation of InvoiceAI.")
    commands = parser.add_subparsers(dest="command", required=True)
    dataset = commands.add_parser("dataset", help="Work on the evaluation datasets.").add_subparsers(dest="action", required=True)
    audit = dataset.add_parser("audit", help="Check a random 25%% of the silver set by eye.")
    audit.add_argument("--silver", type=Path, default=SILVER, help=f"Silver folder (default: {SILVER}).")
    lock = dataset.add_parser("freeze", help="After a passed audit: split into dev/test and fingerprint every file.")
    lock.add_argument("--silver", type=Path, default=SILVER, help=f"Silver folder (default: {SILVER}).")
    args = parser.parse_args(argv)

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


if __name__ == "__main__":
    sys.exit(main())
