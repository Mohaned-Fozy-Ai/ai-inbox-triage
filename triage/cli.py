"""
cli.py — Command-line interface for the triage pipeline.

Entry point for all operations: demo run, production batch, evaluation,
and LLM-backend mode. This is the only layer that prints to stdout —
all library code uses logging.
"""

from __future__ import annotations

import argparse
import logging
import pathlib
import sys
import time

BASE_DIR = pathlib.Path(__file__).parent.parent
SAMPLE_DIR = BASE_DIR / "sample_data"
OUTPUT_DIR = BASE_DIR / "output"


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(level=level, format=fmt, stream=sys.stderr)


def _build_classifier(args: argparse.Namespace):
    from triage.classify import RuleClassifier, LlmClassifier
    threshold = getattr(args, "threshold", 0.6)
    if getattr(args, "llm", False):
        return LlmClassifier(confidence_threshold=threshold)
    return RuleClassifier(confidence_threshold=threshold)


def _build_inbox(args: argparse.Namespace):
    from triage.inbox import CsvInbox, JsonInbox, EmlInbox
    if getattr(args, "csv_file", None):
        return CsvInbox(args.csv_file)
    if getattr(args, "json_file", None):
        return JsonInbox(args.json_file)
    if getattr(args, "eml_dir", None):
        return EmlInbox(args.eml_dir)
    # Default for demo: CSV sample
    return CsvInbox(SAMPLE_DIR / "inbox.csv")


def cmd_run(args: argparse.Namespace) -> None:
    from triage.render import write_csv, write_markdown, write_html

    inbox = _build_inbox(args)
    classifier = _build_classifier(args)
    out_dir = pathlib.Path(getattr(args, "output", OUTPUT_DIR))
    out_dir.mkdir(parents=True, exist_ok=True)

    print("Reading messages...")
    messages = list(inbox.read())
    print(f"  {len(messages)} messages loaded.")

    t0 = time.monotonic()
    print("Classifying...")
    triages = []
    for msg in messages:
        t = classifier.classify(msg)
        triages.append(t)

    elapsed = time.monotonic() - t0
    print(f"  {len(triages)} messages classified in {elapsed:.2f}s.")

    n_human = sum(1 for t in triages if t.needs_human)
    n_critical = sum(1 for t in triages if t.urgency == "critical")

    csv_path = out_dir / "triage.csv"
    md_path = out_dir / "worklist.md"
    html_path = out_dir / "worklist.html"

    write_csv(triages, csv_path)
    write_markdown(triages, md_path)
    write_html(triages, html_path)

    print()
    print(f"Results written to {out_dir}/")
    print(f"  triage.csv    — {len(triages)} rows")
    print(f"  worklist.md   — prioritised Markdown")
    print(f"  worklist.html — visual worklist")
    print()
    print(f"Summary:")
    print(f"  Critical messages : {n_critical}")
    print(f"  Needs human review: {n_human}")

    # Category breakdown
    cat_counts: dict[str, int] = {}
    for t in triages:
        cat_counts[t.category] = cat_counts.get(t.category, 0) + 1
    print()
    print("  Category breakdown:")
    for cat, cnt in sorted(cat_counts.items(), key=lambda x: -x[1]):
        print(f"    {cat:<22} {cnt:>3}")


def cmd_evaluate(args: argparse.Namespace) -> None:
    from triage.evaluate import run_evaluation, print_report

    classifier = _build_classifier(args)
    gold_path = SAMPLE_DIR / "gold_standard.csv"
    messages_path = SAMPLE_DIR / "gold_messages.csv"

    print(f"Running evaluation with {type(classifier).__name__}...")
    results = run_evaluation(
        classifier,
        messages_path=messages_path,
        gold_path=gold_path,
        verbose=getattr(args, "verbose", False),
    )
    print_report(results)


def cmd_demo(args: argparse.Namespace) -> None:
    """Run the full pipeline on sample data with the rule backend."""
    print("=" * 60)
    print("  AI Inbox Triage — DEMO RUN")
    print("=" * 60)
    print()
    print("Backend : RuleClassifier (zero API key required)")
    print(f"Input   : {SAMPLE_DIR / 'inbox.csv'}")
    print(f"Output  : {OUTPUT_DIR}/")
    print()

    # Force rule backend and sample data for demo
    args.llm = False
    args.csv_file = str(SAMPLE_DIR / "inbox.csv")
    args.json_file = None
    args.eml_dir = None
    args.output = str(OUTPUT_DIR)
    args.threshold = 0.6
    cmd_run(args)

    print()
    print("Running evaluation on gold-standard set...")
    args.verbose = False
    cmd_evaluate(args)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m triage",
        description="AI Inbox Triage — classify and prioritise customer messages",
    )
    parser.add_argument("--verbose", action="store_true", help="Debug logging")

    sub = parser.add_subparsers(dest="command")

    # ── run ──────────────────────────────────────────────────────────
    run_p = sub.add_parser("run", help="Process a message inbox")
    run_p.add_argument("--csv-file", help="Path to CSV inbox file")
    run_p.add_argument("--json-file", help="Path to JSON inbox file")
    run_p.add_argument("--eml-dir", help="Directory containing .eml files")
    run_p.add_argument("--llm", action="store_true", help="Use LLM backend")
    run_p.add_argument("--threshold", type=float, default=0.6,
                       help="Confidence threshold for needs_human flag (default 0.6)")
    run_p.add_argument("--output", default=str(OUTPUT_DIR), help="Output directory")
    run_p.set_defaults(func=cmd_run)

    # ── evaluate ─────────────────────────────────────────────────────
    eval_p = sub.add_parser("evaluate", help="Score against gold-standard labels")
    eval_p.add_argument("--llm", action="store_true", help="Use LLM backend")
    eval_p.add_argument("--threshold", type=float, default=0.6)
    eval_p.add_argument("--verbose", action="store_true")
    eval_p.set_defaults(func=cmd_evaluate)

    # ── demo ─────────────────────────────────────────────────────────
    demo_p = sub.add_parser("demo", help="Full demo on sample data (default command)")
    demo_p.set_defaults(func=cmd_demo)

    # Allow --demo as a top-level flag too (matches the standard)
    parser.add_argument("--demo", action="store_true", help="Run demo (alias for 'demo' subcommand)")

    args = parser.parse_args()
    _setup_logging(args.verbose)

    if args.demo or args.command == "demo":
        cmd_demo(args)
    elif args.command and hasattr(args, "func"):
        args.func(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
