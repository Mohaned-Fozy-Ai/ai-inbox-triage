"""
md_writer.py — Write the prioritised worklist as Markdown.

Grouped by urgency (critical → high → normal → low) so the owner reads
the most important messages first without having to sort anything.
"""

from __future__ import annotations

import pathlib
from typing import Iterable

from triage.models import Triage, URGENCIES

_URGENCY_EMOJI = {
    "critical": "🔴",
    "high": "🟠",
    "normal": "🟡",
    "low": "🟢",
}

_URGENCY_ORDER = {u: i for i, u in enumerate(reversed(URGENCIES))}


def write_markdown(triages: Iterable[Triage], path: str | pathlib.Path) -> None:
    """Write a prioritised Markdown worklist."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    records = sorted(triages, key=lambda t: _URGENCY_ORDER.get(t.urgency, 99))

    # Group by urgency
    groups: dict[str, list[Triage]] = {u: [] for u in reversed(URGENCIES)}
    for t in records:
        groups.setdefault(t.urgency, []).append(t)

    lines: list[str] = [
        "# Customer Inbox Worklist",
        "",
        f"**{len(records)} messages processed** — "
        "sorted by urgency, highest first.",
        "",
    ]

    for urgency in reversed(URGENCIES):
        group = groups.get(urgency, [])
        if not group:
            continue
        emoji = _URGENCY_EMOJI.get(urgency, "⚪")
        lines.append(f"## {emoji} {urgency.upper()} ({len(group)})")
        lines.append("")

        for t in group:
            human_flag = " ⚠️ **NEEDS HUMAN REVIEW**" if t.needs_human else ""
            lines.append(f"### {t.message.msg_id} — {t.message.subject[:60]}{human_flag}")
            lines.append("")
            lines.append(f"- **From:** {t.message.sender}")
            lines.append(f"- **Date:** {t.message.date}")
            lines.append(f"- **Category:** {t.category} | **Sentiment:** {t.sentiment} | **Language:** {t.language}")
            lines.append(f"- **Confidence:** {t.confidence:.0%} | **Backend:** {t.backend}")
            lines.append("")
            lines.append(f"> {t.summary}")
            lines.append("")

            if any([
                t.entities.order_ids,
                t.entities.amounts,
                t.entities.tracking_numbers,
            ]):
                lines.append("**Extracted entities:**")
                if t.entities.order_ids:
                    lines.append(f"  - Orders: {', '.join(t.entities.order_ids)}")
                if t.entities.amounts:
                    lines.append(f"  - Amounts: {', '.join(t.entities.amounts)}")
                if t.entities.tracking_numbers:
                    lines.append(f"  - Tracking: {', '.join(t.entities.tracking_numbers)}")
                lines.append("")

            lines.append("<details>")
            lines.append("<summary>Suggested reply (click to expand)</summary>")
            lines.append("")
            lines.append("```")
            lines.append(t.reply_draft)
            lines.append("```")
            lines.append("")
            lines.append("</details>")
            lines.append("")
            lines.append("---")
            lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")
