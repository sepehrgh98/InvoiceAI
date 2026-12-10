"""Command line: `invoiceai run <files or folders>` and `invoiceai review`."""

import argparse
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv

from invoiceai.adapters.loaders import IMAGE_SUFFIXES
from invoiceai.core.checks import CHECKS
from invoiceai.models import Status
from invoiceai.pipeline import build_pipeline
from invoiceai.review.session import ReviewSession

SUPPORTED_SUFFIXES = {".pdf"} | IMAGE_SUFFIXES


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="invoiceai", description="Invoice data extraction with human review.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Extract invoices and save each result to approved/ or needs_review/.")
    run.add_argument("paths", nargs="+", type=Path, help="Invoice files, or folders of invoices.")
    run.add_argument("--config", type=Path, default=Path("config.yaml"), help="Config file (default: config.yaml).")
    review = commands.add_parser("review", help="Work through needs_review/: pick a reading or type each flagged value.")
    review.add_argument("--config", type=Path, default=Path("config.yaml"), help="Config file (default: config.yaml).")
    args = parser.parse_args(argv)

    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    if args.command == "review":
        checks = [CHECKS[name]() for name in config["checks"]]
        ReviewSession(Path(config["output_dir"]), checks).run()
        return 0
    load_dotenv()  # ANTHROPIC_API_KEY from .env, if present
    return run_files(build_pipeline(config), collect_files(args.paths))


def collect_files(paths: list[Path]) -> list[Path]:
    """Files as given; for a folder, its invoice files in name order (skips .gitkeep and the like)."""
    files = []
    for path in paths:
        if path.is_dir():
            files += sorted(p for p in path.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES)
        else:
            files.append(path)
    return files


def run_files(pipeline, files: list[Path]) -> int:
    """Run each file, print one line per file, and a summary. Returns the exit code."""
    approved = review = crashed = 0
    for path in files:
        try:
            result, saved = pipeline.run(path)
        except Exception as error:  # should not happen: the pipeline sends failures to review
            crashed += 1
            print(f"{path.name:45} ERROR         {error}", file=sys.stderr)
            continue
        if result.status is Status.APPROVED:
            approved += 1
        else:
            review += 1
        seconds = result.meta.latency_ms / 1000
        print(f"{path.name:45} {result.status.value:13} {len(result.issues):2} issues  "
              f"${result.meta.cost_usd:.4f}  {seconds:.1f}s  -> {saved}")
    print(f"\n{len(files)} files: {approved} approved, {review} need review" + (f", {crashed} crashed" if crashed else ""))
    return 1 if crashed else 0


if __name__ == "__main__":
    sys.exit(main())
