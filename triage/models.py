"""
models.py — Core data structures for the triage pipeline.

Business problem: Every message arriving in a support inbox needs the same
information extracted before a human can act on it. Centralising that
structure here means every component speaks the same language and the
output is predictable enough to feed downstream automation.
"""

from __future__ import annotations

import dataclasses
from typing import Optional


@dataclasses.dataclass
class Message:
    """A raw incoming message, normalised from any inbox source."""

    msg_id: str
    subject: str
    sender: str
    date: str          # ISO-8601 or original string when unparseable
    body: str
    source: str        # 'csv' | 'json' | 'eml'
    raw: Optional[str] = None   # original text before stripping


CATEGORIES = [
    "order_status",
    "refund_request",
    "shipping_issue",
    "product_question",
    "complaint",
    "spam",
    "other",
]

URGENCIES = ["low", "normal", "high", "critical"]


@dataclasses.dataclass
class Entities:
    """Structured facts extracted from the message body."""

    order_ids: list[str] = dataclasses.field(default_factory=list)
    tracking_numbers: list[str] = dataclasses.field(default_factory=list)
    amounts: list[str] = dataclasses.field(default_factory=list)
    dates: list[str] = dataclasses.field(default_factory=list)
    emails: list[str] = dataclasses.field(default_factory=list)
    phones: list[str] = dataclasses.field(default_factory=list)


@dataclasses.dataclass
class Triage:
    """
    The fully-processed record for one message.

    Every field is required so downstream renderers never need to guard
    against None — the classifier must fill every slot, even if the
    value is a neutral default.
    """

    message: Message
    category: str           # one of CATEGORIES
    urgency: str            # one of URGENCIES
    sentiment: str          # 'positive' | 'neutral' | 'negative'
    language: str           # 'en' | 'ar' | 'mixed' | 'unknown'
    entities: Entities
    summary: str            # one-line human-readable summary
    reply_draft: str        # suggested reply body
    confidence: float       # 0.0 – 1.0
    needs_human: bool       # flagged for human review
    backend: str            # 'rule' | 'llm'
