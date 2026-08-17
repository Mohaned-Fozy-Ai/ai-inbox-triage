"""
json_inbox.py — Reads messages from a JSON array (webhook payload format).

Many modern integrations (Zapier, Make, custom webhooks) deliver batches as
JSON. This adapter supports both a bare array and an object with a "messages"
key so it can handle the two most common shapes without configuration.
"""

from __future__ import annotations

import json
import logging
import pathlib
from typing import Iterator

from triage.inbox.base import InboxReader
from triage.models import Message

logger = logging.getLogger(__name__)


class JsonInbox(InboxReader):
    """Read messages from a JSON file."""

    def __init__(self, path: str | pathlib.Path) -> None:
        self.path = pathlib.Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"JSON inbox not found: {self.path}")

    def read(self) -> Iterator[Message]:
        with self.path.open(encoding="utf-8") as fh:
            data = json.load(fh)

        if isinstance(data, dict):
            records = data.get("messages", [])
        elif isinstance(data, list):
            records = data
        else:
            raise ValueError(f"JSON inbox {self.path}: expected array or object with 'messages' key")

        for i, rec in enumerate(records):
            if not isinstance(rec, dict):
                logger.warning("JSON inbox: skipping non-dict record at index %d", i)
                continue
            msg_id = str(rec.get("id", f"json-{i}"))
            yield Message(
                msg_id=msg_id,
                subject=rec.get("subject", ""),
                sender=rec.get("from", rec.get("sender", "")),
                date=str(rec.get("date", "")),
                body=rec.get("body", ""),
                source="json",
                raw=None,
            )
            logger.debug("JSON: loaded message %s", msg_id)
