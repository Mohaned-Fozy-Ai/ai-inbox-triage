"""
html_writer.py — Professional HTML worklist with RTL support for Arabic.

This is the output a client sees in the demo. Design goals:
  - Works as a standalone file (no CDN, no external assets)
  - Urgency badges drive the visual hierarchy
  - Arabic message blocks use dir="rtl" and a system Arabic font
  - Reply drafts are in a ready-to-copy <pre> block
  - Responsive — readable on desktop and phone
"""

from __future__ import annotations

import html
import pathlib
from typing import Iterable

from triage.models import Triage, URGENCIES

_URGENCY_COLOURS = {
    "critical": ("#7f1d1d", "#fca5a5", "#dc2626"),   # bg-text, badge-bg, badge-text
    "high":     ("#7c2d12", "#fdba74", "#ea580c"),
    "normal":   ("#713f12", "#fde68a", "#d97706"),
    "low":      ("#14532d", "#86efac", "#16a34a"),
}

_URGENCY_ORDER = {u: i for i, u in enumerate(reversed(URGENCIES))}

_CSS = """
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background: #0f172a;
    color: #e2e8f0;
    min-height: 100vh;
    padding: 0 0 4rem;
}
header {
    background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
    border-bottom: 1px solid #334155;
    padding: 2rem 2rem 1.5rem;
}
header h1 { font-size: 1.75rem; font-weight: 700; color: #f8fafc; }
header p  { color: #94a3b8; margin-top: 0.4rem; font-size: 0.9rem; }
.stats {
    display: flex; gap: 1.5rem; flex-wrap: wrap;
    margin-top: 1.2rem;
}
.stat {
    background: #1e293b; border: 1px solid #334155;
    border-radius: 8px; padding: 0.6rem 1.1rem;
    font-size: 0.85rem; color: #cbd5e1;
}
.stat strong { color: #f1f5f9; font-size: 1.1rem; display: block; }
main { max-width: 960px; margin: 0 auto; padding: 2rem 1rem; }
.section-header {
    display: flex; align-items: center; gap: 0.75rem;
    margin: 2.5rem 0 1rem;
    padding-bottom: 0.5rem;
    border-bottom: 2px solid #334155;
}
.section-header h2 { font-size: 1.15rem; font-weight: 600; }
.badge {
    display: inline-block; padding: 0.2rem 0.65rem;
    border-radius: 9999px; font-size: 0.75rem; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.05em;
}
.card {
    background: #1e293b; border: 1px solid #334155;
    border-radius: 12px; padding: 1.4rem 1.6rem;
    margin-bottom: 1.2rem;
    transition: border-color 0.15s;
}
.card:hover { border-color: #475569; }
.card-header {
    display: flex; align-items: flex-start;
    justify-content: space-between; gap: 1rem;
    flex-wrap: wrap;
}
.card-id   { font-size: 0.75rem; color: #64748b; margin-bottom: 0.2rem; }
.card-subj { font-size: 1rem; font-weight: 600; color: #f1f5f9; }
.card-meta {
    display: flex; gap: 0.5rem; flex-wrap: wrap;
    margin-top: 0.8rem; align-items: center;
}
.tag {
    background: #0f172a; border: 1px solid #334155;
    border-radius: 6px; padding: 0.15rem 0.55rem;
    font-size: 0.75rem; color: #94a3b8;
}
.tag-label {
    font-size: 0.65rem; font-weight: 700; letter-spacing: 0.06em;
    color: #64748b; text-transform: uppercase;
    margin-right: 0.3em;
}
.summary {
    margin-top: 1rem; padding: 0.75rem 1rem;
    background: #0f172a; border-left: 3px solid #475569;
    border-radius: 0 8px 8px 0; color: #cbd5e1;
    font-size: 0.9rem; line-height: 1.5;
}
.summary.rtl {
    border-left: none; border-right: 3px solid #475569;
    border-radius: 8px 0 0 8px;
    text-align: right;
}
.entities {
    margin-top: 0.9rem; display: flex; gap: 0.5rem; flex-wrap: wrap;
}
.entity-chip {
    background: #0f172a; border: 1px solid #1d4ed8;
    color: #93c5fd; border-radius: 6px;
    padding: 0.15rem 0.6rem; font-size: 0.78rem;
}
details { margin-top: 1rem; }
summary {
    cursor: pointer; color: #60a5fa; font-size: 0.85rem;
    font-weight: 500; user-select: none;
}
summary:hover { color: #93c5fd; }
.reply-block {
    margin-top: 0.75rem;
    background: #0f172a; border: 1px solid #334155;
    border-radius: 8px; padding: 1rem;
}
.reply-block pre {
    white-space: pre-wrap; word-break: break-word;
    font-family: 'Courier New', monospace;
    font-size: 0.82rem; line-height: 1.55;
    color: #d1fae5;
}
.reply-block pre.rtl { text-align: right; direction: rtl; }
.human-flag {
    background: #7f1d1d; border: 1px solid #dc2626;
    color: #fca5a5; border-radius: 6px;
    padding: 0.15rem 0.6rem; font-size: 0.78rem; font-weight: 600;
}
.confidence-bar {
    height: 4px; border-radius: 2px;
    background: #1e3a5f; margin-top: 0.5rem;
    overflow: hidden;
}
.confidence-fill {
    height: 100%; border-radius: 2px;
    background: linear-gradient(90deg, #1d4ed8, #3b82f6);
}
footer {
    text-align: center; color: #475569;
    font-size: 0.78rem; margin-top: 3rem;
}
@media (max-width: 600px) {
    header { padding: 1.2rem; }
    main   { padding: 1rem 0.5rem; }
    .card  { padding: 1rem; }
}
"""


def _badge(urgency: str) -> str:
    _, bg, fg = _URGENCY_COLOURS.get(urgency, ("#1e293b", "#94a3b8", "#f1f5f9"))
    return (
        f'<span class="badge" style="background:{bg};color:{fg}">'
        f'{html.escape(urgency.upper())}'
        f'</span>'
    )


def _section_colour(urgency: str) -> str:
    colour, _, _ = _URGENCY_COLOURS.get(urgency, ("#334155", "#94a3b8", "#f1f5f9"))
    return colour


def _render_summary_rtl(summary: str) -> str:
    """
    Return HTML for a summary that may begin with a Latin [Label] followed by
    Arabic text.  In an RTL container the browser bidi algorithm would swap the
    Latin bracket group to the visual end of the line, making it appear after the
    Arabic text instead of before it.  We prevent that by wrapping the Latin
    label in an explicit dir="ltr" isolate span so the reading order is
    preserved: label first (visually left), then the Arabic body flows right-to-left.

    Example input:  "[Complaint] | شكوى - خدمة سيئة جدا"
    Output HTML:    <span dir="ltr">[Complaint]</span> | شكوى - خدمة سيئة جدا
    """
    import re as _re
    # Match a bracketed ASCII/Latin label at the start, optionally followed by
    # a separator, then the rest (which may be Arabic or mixed).
    match = _re.match(r"^(\[[^\]]+\])\s*\|\s*(.*)", summary, _re.DOTALL)
    if match:
        label_raw, rest_raw = match.group(1), match.group(2)
        label_html = f'<span dir="ltr">{html.escape(label_raw)}</span>'
        return label_html + ' ‏| ' + html.escape(rest_raw)
    # No recognisable label prefix — escape the whole summary as-is.
    return html.escape(summary)


def write_html(triages: Iterable[Triage], path: str | pathlib.Path) -> None:
    """Write a polished single-file HTML worklist."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    records = sorted(triages, key=lambda t: _URGENCY_ORDER.get(t.urgency, 99))

    # Group by urgency
    groups: dict[str, list[Triage]] = {}
    for t in records:
        groups.setdefault(t.urgency, []).append(t)

    total = len(records)
    needs_human = sum(1 for t in records if t.needs_human)
    critical_count = sum(1 for t in records if t.urgency == "critical")

    # Build stats
    cat_counts: dict[str, int] = {}
    for t in records:
        cat_counts[t.category] = cat_counts.get(t.category, 0) + 1

    parts: list[str] = [
        '<!DOCTYPE html>',
        '<html lang="en">',
        '<head>',
        '<meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
        '<title>Inbox Triage Worklist</title>',
        f'<style>{_CSS}</style>',
        '</head>',
        '<body>',
        '<header>',
        '<h1>Inbox Triage Worklist</h1>',
        '<p>AI-generated priority queue &mdash; review and send the drafted replies below</p>',
        '<div class="stats">',
        f'<div class="stat"><strong>{total}</strong>Messages Processed</div>',
        f'<div class="stat"><strong>{needs_human}</strong>Need Human Review</div>',
        f'<div class="stat"><strong>{critical_count}</strong>Critical</div>',
    ]

    for cat, cnt in sorted(cat_counts.items(), key=lambda x: -x[1]):
        parts.append(f'<div class="stat"><strong>{cnt}</strong>{html.escape(cat.replace("_", " ").title())}</div>')

    parts += ['</div>', '</header>', '<main>']

    for urgency in reversed(URGENCIES):
        group = groups.get(urgency, [])
        if not group:
            continue

        sec_colour = _section_colour(urgency)
        parts.append('<div class="section-header">')
        parts.append(f'<span style="width:4px;height:24px;background:{sec_colour};border-radius:2px;display:inline-block"></span>')
        parts.append(f'<h2>{html.escape(urgency.upper())} — {len(group)} message{"s" if len(group) != 1 else ""}</h2>')
        parts.append('</div>')

        for t in group:
            is_ar = t.language in ("ar", "mixed")
            dir_attr = ' dir="rtl"' if is_ar else ''
            conf_pct = int(t.confidence * 100)

            parts.append('<div class="card">')
            parts.append('<div class="card-header">')
            parts.append('<div>')
            parts.append(f'<div class="card-id">ID: {html.escape(t.message.msg_id)} &nbsp;|&nbsp; {html.escape(t.message.date[:19])}</div>')
            parts.append(f'<div class="card-subj">{html.escape(t.message.subject[:80])}</div>')
            parts.append('</div>')
            parts.append('<div style="display:flex;flex-direction:column;align-items:flex-end;gap:4px">')
            parts.append(_badge(t.urgency))
            if t.needs_human:
                parts.append('<span class="human-flag">⚠ Needs Review</span>')
            parts.append('</div>')
            parts.append('</div>')  # card-header

            # Confidence bar
            parts.append(f'<div class="confidence-bar"><div class="confidence-fill" style="width:{conf_pct}%"></div></div>')

            # Meta tags
            parts.append('<div class="card-meta">')
            parts.append(f'<span class="tag"><span class="tag-label">CATEGORY</span> {html.escape(t.category.replace("_"," "))}</span>')
            parts.append(f'<span class="tag"><span class="tag-label">SENT</span> {html.escape(t.sentiment)}</span>')
            parts.append(f'<span class="tag"><span class="tag-label">LANG</span> {html.escape(t.language)}</span>')
            parts.append(f'<span class="tag"><span class="tag-label">CONF</span> {conf_pct}%</span>')
            parts.append(f'<span class="tag"><span class="tag-label">VIA</span> {html.escape(t.backend)}</span>')
            parts.append(f'<span class="tag"><span class="tag-label">FROM</span> {html.escape(t.message.sender[:40])}</span>')
            parts.append('</div>')  # card-meta

            # Summary — for RTL messages, isolate any leading [Label] so Latin
            # text does not visually swap with the Arabic content.
            summary_cls = "summary rtl" if is_ar else "summary"
            if is_ar:
                summary_html = _render_summary_rtl(t.summary)
            else:
                summary_html = html.escape(t.summary)
            parts.append(f'<div class="{summary_cls}"{dir_attr}>{summary_html}</div>')

            # Entities
            ent_chips: list[str] = []
            for oid in t.entities.order_ids:
                ent_chips.append(f'<span class="entity-chip"><span class="tag-label">ORDER</span> #{html.escape(oid)}</span>')
            for amt in t.entities.amounts:
                ent_chips.append(f'<span class="entity-chip"><span class="tag-label">AMT</span> {html.escape(amt)}</span>')
            for trk in t.entities.tracking_numbers:
                ent_chips.append(f'<span class="entity-chip"><span class="tag-label">TRACK</span> {html.escape(trk)}</span>')
            if ent_chips:
                parts.append('<div class="entities">' + "".join(ent_chips) + '</div>')

            # Reply draft
            reply_cls = "rtl" if is_ar else ""
            parts.append('<details>')
            parts.append('<summary>Suggested reply &mdash; click to expand</summary>')
            parts.append('<div class="reply-block">')
            parts.append(f'<pre class="{reply_cls}"{dir_attr}>{html.escape(t.reply_draft)}</pre>')
            parts.append('</div>')
            parts.append('</details>')

            parts.append('</div>')  # card

    parts += [
        '</main>',
        '<footer>Generated by ai-inbox-triage &mdash; AI Automation by Mohaned Fozy</footer>',
        '</body>',
        '</html>',
    ]

    path.write_text("\n".join(parts), encoding="utf-8")
