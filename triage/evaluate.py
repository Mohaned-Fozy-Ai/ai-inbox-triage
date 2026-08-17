"""
evaluate.py — Evaluation harness against a hand-labelled gold-standard set.

Business problem: 'how accurate is the AI?' is the first question every
client asks. This module gives an honest, reproducible answer by running
the active classifier against messages whose correct category is known
and measuring the gap.

The gold-standard labels are stored in sample_data/gold_standard.csv so
they can be inspected and corrected by anyone without touching code.
"""

from __future__ import annotations

import csv
import logging
import pathlib
import time
from collections import defaultdict
from typing import Optional

from triage.classify.base import Classifier
from triage.inbox.csv_inbox import CsvInbox
from triage.models import CATEGORIES, Message

logger = logging.getLogger(__name__)


def load_gold_standard(path: str | pathlib.Path) -> dict[str, str]:
    """
    Load hand-labelled gold-standard data.

    CSV must have columns: id, true_category.
    Returns a dict mapping msg_id → true_category.
    """
    path = pathlib.Path(path)
    labels: dict[str, str] = {}
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            msg_id = row["id"].strip()
            cat = row["true_category"].strip()
            if cat in CATEGORIES:
                labels[msg_id] = cat
            else:
                logger.warning("Gold standard: unknown category %r for msg %s", cat, msg_id)
    return labels


def run_evaluation(
    classifier: Classifier,
    messages_path: str | pathlib.Path,
    gold_path: str | pathlib.Path,
    verbose: bool = False,
) -> dict:
    """
    Run the classifier on the gold-standard message set and measure accuracy.

    Returns a result dict with overall accuracy, per-category metrics,
    and a confusion matrix.
    """
    labels = load_gold_standard(gold_path)
    inbox = CsvInbox(messages_path)

    predictions: dict[str, str] = {}
    t0 = time.monotonic()
    for msg in inbox.read():
        if msg.msg_id not in labels:
            continue
        triage = classifier.classify(msg)
        predictions[msg.msg_id] = triage.category

    elapsed = time.monotonic() - t0

    # Build confusion matrix
    # confusion[true][predicted] = count
    confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    correct = 0
    total = 0

    for msg_id, true_cat in labels.items():
        if msg_id not in predictions:
            logger.warning("No prediction for message %s", msg_id)
            continue
        pred_cat = predictions[msg_id]
        confusion[true_cat][pred_cat] += 1
        if true_cat == pred_cat:
            correct += 1
        total += 1
        if verbose and true_cat != pred_cat:
            logger.info("MISMATCH %s: true=%s predicted=%s", msg_id, true_cat, pred_cat)

    overall_accuracy = correct / total if total else 0.0

    # Per-category metrics
    per_category: dict[str, dict] = {}
    for cat in CATEGORIES:
        tp = confusion[cat][cat]
        fn = sum(confusion[cat][p] for p in CATEGORIES if p != cat)
        fp = sum(confusion[t][cat] for t in CATEGORIES if t != cat)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        support = tp + fn
        per_category[cat] = {
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "f1": round(f1, 3),
            "support": support,
        }

    return {
        "overall_accuracy": round(overall_accuracy, 4),
        "correct": correct,
        "total": total,
        "elapsed_seconds": round(elapsed, 3),
        "per_category": per_category,
        "confusion": {t: dict(p) for t, p in confusion.items()},
    }


def print_report(results: dict) -> None:
    """Print a human-readable evaluation report to stdout."""
    acc = results["overall_accuracy"]
    print(f"\n{'='*60}")
    print(f"  EVALUATION RESULTS")
    print(f"{'='*60}")
    print(f"  Overall accuracy : {acc:.1%}  ({results['correct']}/{results['total']})")
    print(f"  Runtime          : {results['elapsed_seconds']:.2f}s")
    print()
    print(f"  {'Category':<20} {'P':>6} {'R':>6} {'F1':>6} {'N':>5}")
    print(f"  {'-'*20} {'-'*6} {'-'*6} {'-'*6} {'-'*5}")
    for cat, m in results["per_category"].items():
        if m["support"] == 0:
            continue
        print(
            f"  {cat:<20} {m['precision']:>6.1%} {m['recall']:>6.1%} "
            f"{m['f1']:>6.1%} {m['support']:>5}"
        )

    print()
    print("  CONFUSION MATRIX (rows=true, cols=predicted)")
    cats_with_data = [c for c in CATEGORIES if any(
        results["confusion"].get(c, {}).get(p, 0) > 0 or
        results["confusion"].get(t, {}).get(c, 0) > 0
        for p in CATEGORIES for t in CATEGORIES
    )]
    row_label = "true\\pred"
    header = f"  {row_label:<20}" + "".join(f"{c[:6]:>8}" for c in CATEGORIES)
    print(header)
    for true_cat in CATEGORIES:
        row_data = results["confusion"].get(true_cat, {})
        if sum(row_data.values()) == 0 and not any(
            results["confusion"].get(t, {}).get(true_cat, 0) for t in CATEGORIES
        ):
            continue
        row = f"  {true_cat:<20}"
        for pred_cat in CATEGORIES:
            count = row_data.get(pred_cat, 0)
            row += f"{'['+str(count)+']' if count else '·':>8}"
        print(row)
    print(f"{'='*60}\n")
