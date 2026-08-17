"""
csv_inbox.py — Reads messages from a CSV file exported from helpdesk tools.

Helpdesk platforms like Freshdesk, Zoho, and many Shopify apps can export
their ticket queue as CSV. This adapter handles that export format without
requiring any third-party library.

Expected columns: id, subject, from, date, body
(extra columns are silently ignored).
"""

from __future__ import annotations

import csv
import logging
import pathlib
from typing import Iterator

from triage.inbox.base import InboxReader
from triage.models import Message

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = {"id", "subject", "from", "date", "body"}


class CsvInbox(InboxReader):
    """Read messages from a CSV file."""

    def __init__(self, path: str | pathlib.Path) -> None:
        self.path = pathlib.Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"CSV inbox not found: {self.path}")

    def read(self) -> Iterator[Message]:
        with self.path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                logger.warning("CSV file %s is empty", self.path)
                return

            missing = REQUIRED_COLUMNS - {c.strip().lower() for c in reader.fieldnames}
            if missing:
                raise ValueError(
                    f"CSV inbox {self.path} is missing columns: {missing}"
                )

            for i, row in enumerate(reader):
                row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k is not None}
                msg_id = row.get("id") or f"csv-{i}"
                yield Message(
                    msg_id=msg_id,
                    subject=row.get("subject", ""),
                    sender=row.get("from", ""),
                    date=row.get("date", ""),
                    body=row.get("body", ""),
                    source="csv",
                    raw=None,
                )
                logger.debug("CSV: loaded message %s", msg_id)
