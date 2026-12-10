"""Freeze the silver set: only after a passed audit, split into dev and test, and fingerprint every file.

    dev   10 invoices (6 clean, 4 broken): used while building, and for any prompt change
    test  30 invoices (19 clean, 11 broken): run only for the final numbers

split.json holds the two lists and the SHA-256 of every invoice and key file, so
a test fails if a frozen file is changed later.

    invoiceai-eval dataset freeze
"""

import hashlib
import json
import random
from pathlib import Path

from evaluation.answer_key import load_key
from evaluation.dataset.audit import SILVER, read_log, sample_size
from invoiceai.models import Status

DEV_CLEAN, DEV_BROKEN = 6, 4  # keeps the 25 / 15 mix of the whole set
SEED = "silver-split"
SPLIT = "split.json"


class NotReady(Exception):
    """The audit has not passed, so the set cannot be frozen."""


def audit_result(silver: Path, total: int) -> int:
    """The latest audit round if it is complete with no reject. Raises NotReady otherwise."""
    log = read_log(silver)
    if not log:
        raise NotReady("No audit yet: run `invoiceai-eval dataset audit` first.")
    latest = max(entry["round"] for entry in log)
    decisions = [entry for entry in log if entry["round"] == latest]
    if len(decisions) < sample_size(total):
        raise NotReady(f"Audit round {latest} is not finished: {len(decisions)} of {sample_size(total)} checked.")
    rejected = [entry["file"] for entry in decisions if entry["decision"] == "reject"]
    if rejected:
        raise NotReady(f"Audit round {latest} rejected {', '.join(rejected)}: fix them and audit a new round.")
    return latest


def split(clean: list[str], broken: list[str]) -> tuple[list[str], list[str]]:
    """Dev and test file lists, keeping the clean/broken mix. The same input always gives the same split."""
    rng = random.Random(SEED)
    dev = rng.sample(sorted(clean), DEV_CLEAN) + rng.sample(sorted(broken), DEV_BROKEN)
    test = [name for name in sorted(clean + broken) if name not in dev]
    return sorted(dev), test


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprints(silver: Path, names: list[str]) -> dict[str, str]:
    """SHA-256 of every invoice file and its key, by path inside the silver folder."""
    paths = [f"files/{name}" for name in names] + [f"keys/{name}.json" for name in names]
    return {path: fingerprint(silver / path) for path in sorted(paths)}


def freeze(silver: Path = SILVER) -> dict:
    """Check the audit, split, fingerprint, and write split.json. Returns what was written."""
    keys = {path.name.removesuffix(".json"): load_key(path) for path in (silver / "keys").glob("*.json")}
    audit_round = audit_result(silver, len(keys))
    clean = [name for name, key in keys.items() if key.expected_status is Status.APPROVED]
    broken = [name for name, key in keys.items() if key.expected_status is Status.NEEDS_REVIEW]
    dev, test = split(clean, broken)
    frozen = {
        "seed": SEED,
        "audit_round": audit_round,
        "dev": dev,
        "test": test,
        "sha256": fingerprints(silver, sorted(keys)),
    }
    (silver / SPLIT).write_text(json.dumps(frozen, indent=2) + "\n", encoding="utf-8")
    return frozen
