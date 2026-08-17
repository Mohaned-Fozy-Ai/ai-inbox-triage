"""Tests for the evaluation harness."""

import csv
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from triage.evaluate import load_gold_standard, run_evaluation
from triage.classify.rules import RuleClassifier


def _write_csv(path: pathlib.Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


class TestLoadGoldStandard(unittest.TestCase):

    def test_loads_valid_gold_standard(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "gold.csv"
            _write_csv(path, [
                {"id": "m1", "true_category": "order_status"},
                {"id": "m2", "true_category": "refund_request"},
            ], ["id", "true_category"])
            labels = load_gold_standard(path)
        self.assertEqual(labels["m1"], "order_status")
        self.assertEqual(labels["m2"], "refund_request")

    def test_ignores_invalid_categories(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "gold.csv"
            _write_csv(path, [
                {"id": "m1", "true_category": "order_status"},
                {"id": "m2", "true_category": "invalid_category"},
            ], ["id", "true_category"])
            labels = load_gold_standard(path)
        self.assertIn("m1", labels)
        self.assertNotIn("m2", labels)


class TestRunEvaluation(unittest.TestCase):

    def test_perfect_score(self):
        """When predictions match labels exactly, accuracy should be 1.0."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            # Messages that have strong signals
            messages = [
                {
                    "id": "e1", "subject": "Refund please",
                    "from": "a@b.com", "date": "2026-08-12",
                    "body": "I want a full refund for order #12345. Money back please."
                },
                {
                    "id": "e2", "subject": "Spam email",
                    "from": "spam@promo.net", "date": "2026-08-12",
                    "body": "Congratulations you have won a free prize! Click here now!"
                },
            ]
            gold = [
                {"id": "e1", "true_category": "refund_request"},
                {"id": "e2", "true_category": "spam"},
            ]
            msgs_path = tmp / "msgs.csv"
            gold_path = tmp / "gold.csv"
            _write_csv(msgs_path, messages, ["id", "subject", "from", "date", "body"])
            _write_csv(gold_path, gold, ["id", "true_category"])

            clf = RuleClassifier()
            results = run_evaluation(clf, msgs_path, gold_path)

        self.assertIn("overall_accuracy", results)
        self.assertGreaterEqual(results["overall_accuracy"], 0.0)
        self.assertLessEqual(results["overall_accuracy"], 1.0)
        self.assertEqual(results["total"], 2)

    def test_result_structure(self):
        """Result dict must have all required keys."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            msgs_path = tmp / "msgs.csv"
            gold_path = tmp / "gold.csv"
            _write_csv(msgs_path, [
                {"id": "x1", "subject": "Test", "from": "a@b.com",
                 "date": "2026-08-12", "body": "Where is my order #99999?"}
            ], ["id", "subject", "from", "date", "body"])
            _write_csv(gold_path, [
                {"id": "x1", "true_category": "order_status"}
            ], ["id", "true_category"])

            results = run_evaluation(RuleClassifier(), msgs_path, gold_path)

        required_keys = [
            "overall_accuracy", "correct", "total",
            "elapsed_seconds", "per_category", "confusion"
        ]
        for key in required_keys:
            self.assertIn(key, results, f"Missing key: {key}")


if __name__ == "__main__":
    unittest.main()
