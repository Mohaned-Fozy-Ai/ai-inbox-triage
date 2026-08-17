"""
classify — Interchangeable classification backends.

Both backends implement the same Classifier interface so the pipeline
never needs to know which one is active. The default is RuleClassifier
so the system runs with zero configuration and zero cost.
"""

from triage.classify.base import Classifier
from triage.classify.rules import RuleClassifier
from triage.classify.llm import LlmClassifier

__all__ = ["Classifier", "RuleClassifier", "LlmClassifier"]
