"""Tests for evaluation/dataset/audit.py, freeze.py and the frozen silver set. Scripted input, no API calls."""

import json
import shutil
from pathlib import Path

import pytest

from evaluation.answer_key import load_key
from evaluation.cli import main
from evaluation.dataset.audit import Audit, read_log, sample
from evaluation.dataset.freeze import NotReady, fingerprint, freeze, split
from invoiceai.models import Status

SILVER = Path(__file__).parents[2] / "datasets" / "silver"


@pytest.fixture
def silver(tmp_path):
    """A copy of the real specs and keys, with small stand-in invoice files."""
    shutil.copytree(SILVER / "specs", tmp_path / "specs")
    shutil.copytree(SILVER / "keys", tmp_path / "keys")
    (tmp_path / "files").mkdir()
    for key in (tmp_path / "keys").glob("*.json"):
        (tmp_path / "files" / key.name.removesuffix(".json")).write_bytes(key.name.encode())
    return tmp_path


def run_audit(silver: Path, answers: list[str]) -> tuple[list[str], list[Path]]:
    """Run one audit with scripted answers. Returns what was printed and what was opened."""
    said, opened, script = [], [], iter(answers)

    def ask(prompt: str) -> str:
        try:
            return next(script)
        except StopIteration:
            raise EOFError from None

    Audit(silver, ask=ask, say=said.append, open_file=opened.append).run()
    return said, opened


def accept_all(count: int = 10) -> list[str]:
    return ["a", ""] * count  # accept, empty note


# --- sampling ---------------------------------------------------------------------


def test_same_round_same_sample_next_round_different():
    files = [f"A{n:02d}.pdf" for n in range(1, 41)]

    assert sample(files, 1) == sample(files, 1)
    assert sample(files, 1) != sample(files, 2)
    assert len(sample(files, 1)) == 10


# --- audit --------------------------------------------------------------------------


def test_audit_opens_shows_and_logs_ten_invoices(silver):
    said, opened = run_audit(silver, accept_all())

    log = read_log(silver)
    assert len(log) == 10 and len(opened) == 10
    assert {entry["round"] for entry in log} == {1}
    assert all(entry["decision"] == "accept" for entry in log)
    assert opened[0] == silver / "files" / log[0]["file"]
    assert any(line.strip().startswith("Total") for line in said)
    assert said[-1].strip() == "Round 1 done: 10 accepted, 0 rejected."


def test_audit_logs_a_reject_with_its_note(silver):
    run_audit(silver, ["r", "total printed in the wrong place"] + accept_all(9))

    first = read_log(silver)[0]
    assert first["decision"] == "reject"
    assert first["note"] == "total printed in the wrong place"


def test_audit_asks_again_on_a_wrong_answer(silver):
    said, _ = run_audit(silver, ["x"] + accept_all())

    assert "  Please type a or r." in said
    assert len(read_log(silver)) == 10


def test_stopped_round_is_resumed(silver):
    run_audit(silver, accept_all(4))  # stops after 4 (end of input)
    run_audit(silver, accept_all(6))

    log = read_log(silver)
    assert len(log) == 10 and {entry["round"] for entry in log} == {1}
    assert len({entry["file"] for entry in log}) == 10


def test_finished_round_starts_a_new_sample(silver):
    run_audit(silver, accept_all())
    run_audit(silver, accept_all())

    log = read_log(silver)
    assert [entry["round"] for entry in log].count(2) == 10
    first = {entry["file"] for entry in log if entry["round"] == 1}
    second = {entry["file"] for entry in log if entry["round"] == 2}
    assert first != second


# --- freeze ---------------------------------------------------------------------------


def test_freeze_needs_an_audit(silver):
    with pytest.raises(NotReady, match="No audit yet"):
        freeze(silver)


def test_freeze_needs_a_finished_round(silver):
    run_audit(silver, accept_all(3))

    with pytest.raises(NotReady, match="not finished: 3 of 10"):
        freeze(silver)


def test_freeze_refuses_a_round_with_a_reject(silver):
    run_audit(silver, ["r", "bad"] + accept_all(9))

    with pytest.raises(NotReady, match="rejected"):
        freeze(silver)


def test_freeze_after_a_passed_audit(silver):
    run_audit(silver, accept_all())

    frozen = freeze(silver)

    assert frozen["audit_round"] == 1
    assert len(frozen["dev"]) == 10 and len(frozen["test"]) == 30
    assert not set(frozen["dev"]) & set(frozen["test"])
    assert json.loads((silver / "split.json").read_text()) == frozen
    assert len(frozen["sha256"]) == 80  # 40 invoices + 40 keys


def test_split_keeps_the_mix_and_is_repeatable():
    clean = [f"A{n:02d}.pdf" for n in range(1, 26)]
    broken = [f"B{n:02d}.pdf" for n in range(1, 16)]

    dev, test = split(clean, broken)

    assert split(clean, broken) == (dev, test)
    assert sum(name.startswith("A") for name in dev) == 6
    assert sum(name.startswith("B") for name in dev) == 4
    assert sum(name.startswith("A") for name in test) == 19


# --- the committed, frozen silver set ---------------------------------------------------


@pytest.mark.skipif(not (SILVER / "split.json").exists(), reason="silver set not frozen yet")
def test_frozen_files_are_unchanged():
    frozen = json.loads((SILVER / "split.json").read_text(encoding="utf-8"))

    for path, expected in frozen["sha256"].items():
        assert fingerprint(SILVER / path) == expected, f"{path} changed after the freeze"


@pytest.mark.skipif(not (SILVER / "split.json").exists(), reason="silver set not frozen yet")
def test_frozen_split_covers_every_invoice_once():
    frozen = json.loads((SILVER / "split.json").read_text(encoding="utf-8"))
    keys = [load_key(path) for path in (SILVER / "keys").glob("*.json")]

    assert sorted(frozen["dev"] + frozen["test"]) == sorted(key.file for key in keys)
    dev_broken = [key for key in keys if key.file in frozen["dev"] and key.expected_status is Status.NEEDS_REVIEW]
    assert len(dev_broken) == 4


# --- invoiceai-eval -------------------------------------------------------------------


def test_cli_help_works(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["dataset", "--help"])

    assert caught.value.code == 0
    assert "25% of the silver set" in capsys.readouterr().out


def test_cli_freeze_without_audit_fails_politely(silver, capsys):
    assert main(["dataset", "freeze", "--silver", str(silver)]) == 1
    assert "Not frozen: No audit yet" in capsys.readouterr().out
