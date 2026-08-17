"""
base.py — Abstract interface every inbox adapter must implement.

All adapters return an iterator of Message objects so the pipeline can
stream large inboxes without loading everything into memory.
"""

from __future__ import annotations

import abc
from typing import Iterator

from triage.models import Message


class InboxReader(abc.ABC):
    """Single interface for all message sources."""

    @abc.abstractmethod
    def read(self) -> Iterator[Message]:
        """Yield normalised Message objects one at a time."""
        ...
