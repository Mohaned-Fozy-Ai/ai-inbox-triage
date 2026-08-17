"""
base.py — Abstract interface every classifier backend must implement.

Keeping the interface minimal (one method, one return type) makes it
trivial to add new backends — GPT-4o, Claude, a fine-tuned local model —
without touching the rest of the pipeline.
"""

from __future__ import annotations

import abc

from triage.models import Message, Triage


class Classifier(abc.ABC):
    """Classify a single message and return a fully-populated Triage record."""

    @abc.abstractmethod
    def classify(self, message: Message) -> Triage:
        """
        Process one message and return a Triage record.

        Must never raise — on any internal failure, return a Triage with
        category='other', confidence=0.0, and needs_human=True.
        """
        ...
