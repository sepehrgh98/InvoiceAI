"""The eval runner: run a setup over the evaluation datasets and keep the raw outputs.

A setup is a pipeline config in evaluation/setups/. The runner builds the real
pipeline from it and runs every invoice of the split through it, unchanged, so
the eval sees exactly what a user gets. Scoring is separate (report.py).

    --split dev    silver dev (10 invoices), for building
    --split test   golden x 3 runs + silver test x 1 run, for the final numbers

Outputs, per setup, dataset and run:

    results/runs/<setup>/<dataset>/run<k>/approved/  needs_review/  readings.jsonl  manifest.json

An invoice that already has an output is skipped, so an interrupted run resumes
without paying twice. Invoices run one at a time, so latency is not distorted.
"""

import json
import os
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import ollama
import yaml

from invoiceai.pipeline import Pipeline, build_pipeline

SETUPS = Path(__file__).parent / "setups"
RESULTS = Path("results/runs")
GOLDEN = Path("datasets/golden")
SILVER = Path("datasets/silver")
GOLDEN_RUNS = 3  # golden is small: repeat it to see how stable each metric is
OUTPUT_FOLDERS = ("approved", "needs_review")


class SetupError(Exception):
    """A setup cannot run: unknown name, missing API key, or the local model is not available."""


@dataclass(frozen=True)
class Job:
    """One dataset of a split: its files and how many times to run them."""

    dataset: str  # "golden", "silver-dev" or "silver-test"
    files: list[Path]
    runs: int


def setup_names() -> list[str]:
    return sorted(path.stem for path in SETUPS.glob("*.yaml"))


def load_setup(name: str) -> dict:
    path = SETUPS / f"{name}.yaml"
    if not path.exists():
        raise SetupError(f"Unknown setup '{name}'. Known setups: {', '.join(setup_names())}.")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def jobs_for(split: str, golden: Path = GOLDEN, silver: Path = SILVER) -> list[Job]:
    """dev: silver dev once. test: golden GOLDEN_RUNS times, then silver test once."""
    frozen = json.loads((silver / "split.json").read_text(encoding="utf-8"))
    silver_files = [silver / "files" / name for name in frozen[split]]
    if split == "dev":
        return [Job("silver-dev", silver_files, 1)]
    golden_files = sorted(path for path in (golden / "files").iterdir() if path.is_file() and not path.name.startswith("."))
    return [Job("golden", golden_files, GOLDEN_RUNS), Job("silver-test", silver_files, 1)]


def preflight(config: dict, ollama_models: Callable[[], list[str]] | None = None) -> None:
    """Fail before spending anything: Claude needs ANTHROPIC_API_KEY, a local model must be pulled."""
    readers = [config["reader"]] + ([config["checker"]] if "checker" in config else [])
    for reader in readers:
        if reader["type"] in ("claude", "ocr") and not os.environ.get("ANTHROPIC_API_KEY"):
            raise SetupError("ANTHROPIC_API_KEY is not set (add it to .env).")
        if reader["type"] == "ollama":
            available = (ollama_models or _pulled_ollama_models)()
            if reader["model"] not in available:
                raise SetupError(f"Ollama model '{reader['model']}' is not available. Run: ollama pull {reader['model']}")


def run_setup(
    name: str,
    config: dict,
    jobs: list[Job],
    results: Path = RESULTS,
    build: Callable[[dict], Pipeline] = build_pipeline,
    say: Callable[[str], None] = print,
) -> int:
    """Run one setup over every job. Returns the number of invoices processed (skipped ones not counted)."""
    processed = 0
    for job in jobs:
        for run in range(1, job.runs + 1):
            out = results / name / job.dataset / f"run{run}"
            pipeline = build(config | {"output_dir": str(out)})
            _write_manifest(out, name, config, job, run)
            done = _finished(out)
            todo = [path for path in job.files if path.name not in done]
            say(f"{name} / {job.dataset} / run {run}: {len(todo)} to run, {len(job.files) - len(todo)} already done")
            for number, path in enumerate(todo, 1):
                result, _ = pipeline.run(path)
                processed += 1
                say(f"  [{number}/{len(todo)}] {path.name}: {result.status.value}")
    return processed


def _finished(out: Path) -> set[str]:
    """Names of the invoices that already have an output in this run."""
    return {path.name.removesuffix(".json") for folder in OUTPUT_FOLDERS for path in (out / folder).glob("*.json")}


def _write_manifest(out: Path, name: str, config: dict, job: Job, run: int) -> None:
    """What was run and from which code: written once, when the run starts."""
    path = out / "manifest.json"
    if path.exists():
        return
    out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "setup": name,
        "dataset": job.dataset,
        "run": run,
        "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": _git_commit(),
        "files": [file.name for file in job.files],
        "config": {key: value for key, value in config.items() if key != "output_dir"},
    }
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def _git_commit() -> str:
    """The current commit, with "+changes" when the working tree has uncommitted changes.

    results/ is left out: a run's own outputs are not a change to the code.
    """
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        status = ["git", "status", "--porcelain", "--", ".", ":(exclude)results"]
        dirty = subprocess.run(status, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return commit + ("+changes" if dirty else "")


def _pulled_ollama_models() -> list[str]:
    try:
        return [model.model for model in ollama.list().models]
    except Exception as error:  # Ollama not running, or not installed
        raise SetupError(f"Cannot reach Ollama ({error}). Start it with: ollama serve") from error
