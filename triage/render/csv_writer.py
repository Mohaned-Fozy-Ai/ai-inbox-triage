"""
csv_writer.py — Write triage results to a flat CSV file.

The CSV is the source of truth for downstream automation — it can be
imported into any spreadsheet, CRM, or BI tool without additional
transformation.
"""

from __future__ import annotations

import csv
import pathlib
from typing import Iterable

from triage.models import Triage

FIELDNAMES = [
    "msg_id", "date", "sender", "subject",
    "category", "urgency", "sentiment", "language",
    "confidence", "needs_human", "backend",
    "summary",
    "order_ids", "tracking_numbers", "amounts", "dates", "emails", "phones",
    "reply_draft",
]


def write_csv(triages: Iterable[Triage], path: str | pathlib.Path) -> int:
    """Write all triage records to a CSV file. Returns the row count."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    rows_written = 0
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDNAMES)
        writer.writeheader()
        for t in triages:
            writer.writerow({
                "msg_id": t.message.msg_id,
                "date": t.message.date,
                "sender": t.message.sender,
                "subject": t.message.subject,
                "category": t.category,
                "urgency": t.urgency,
                "sentiment": t.sentiment,
                "language": t.language,
                "confidence": f"{t.confidence:.3f}",
                "needs_human": str(t.needs_human),
                "backend": t.backend,
                "summary": t.summary,
                "order_ids": "|".join(t.entities.order_ids),
                "tracking_numbers": "|".join(t.entities.tracking_numbers),
                "amounts": "|".join(t.entities.amounts),
                "dates": "|".join(t.entities.dates),
                "emails": "|".join(t.entities.emails),
                "phones": "|".join(t.entities.phones),
                "reply_draft": t.reply_draft,
            })
            rows_written += 1

    return rows_written
