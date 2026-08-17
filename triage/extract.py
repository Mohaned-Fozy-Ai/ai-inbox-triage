"""
extract.py — Regex-based entity extraction from message text.

Business problem: a support agent reading a message must manually scan
for order numbers, tracking codes, amounts, and contact details before
they can act. This module does that scan automatically and returns
structured data so the human can act immediately.

Patterns are deliberately broad to reduce false negatives — missing an
order number is worse than capturing a non-order string that a human
can ignore.
"""

from __future__ import annotations

import re

from triage.models import Entities

# --- Compiled patterns ---

# Order IDs: ORD-12345, #12345, Order 12345, رقم الطلب 12345
_ORDER = re.compile(
    r"(?i)\b(?:order\s*(?:id|no|number|#)?[:\s#]*|#ORD-|ORD-)(\d{4,10})\b"
    r"|#(\d{5,10})\b"
    r"|(?:رقم\s+(?:الطلب|الاوردر|الاوردر)[:\s]*)(\d{4,10})\b"
)

# Tracking numbers: standard courier formats
# UPS: 1Z + 16 alphanumeric
# FedEx: 12 or 15 or 20 digits
# USPS: 22 or 26 digits
# DHL: 10-digit
_TRACKING = re.compile(
    r"\b(1Z[0-9A-Z]{16})\b"                   # UPS
    r"|\b(\d{12}|\d{15}|\d{20})\b"             # FedEx
    r"|\b(\d{22}|\d{26})\b"                    # USPS
    r"|\b([0-9]{10})\b"                         # DHL / generic
)

# Amounts: $123.45, USD 50, 200 EGP, ١٠٠ جنيه
_AMOUNT = re.compile(
    r"(?:USD|EGP|EUR|GBP|SAR|\$|£|€)\s?[\d,]+(?:\.\d{2})?"
    r"|[\d,]+(?:\.\d{2})?\s?(?:USD|EGP|EUR|GBP|SAR|dollars?|pounds?|جنيه|دولار|يورو)",
    re.IGNORECASE,
)

# Dates: 2024-01-15, 15/01/2024, January 15 2024, 15 Jan 2024
_DATE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b"
    r"|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"
    r"|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}(?:,?\s+\d{4})?\b",
    re.IGNORECASE,
)

# Email addresses
_EMAIL = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")

# Phone numbers: international and local Egyptian formats
_PHONE = re.compile(
    r"\+?\d[\d\s\-().]{8,}\d"
    r"|\b01[0125]\d{8}\b"     # Egyptian mobile
)


def extract_entities(text: str) -> Entities:
    """
    Extract structured entities from free-form message text.

    Returns an Entities dataclass with deduplicated lists.
    Empty lists when nothing is found — never raises.
    """
    order_ids: list[str] = []
    for m in _ORDER.finditer(text):
        val = m.group(1) or m.group(2) or (m.group(3) if m.lastindex and m.lastindex >= 3 else None)
        if val and val not in order_ids:
            order_ids.append(val)

    tracking: list[str] = []
    for m in _TRACKING.finditer(text):
        val = next((g for g in m.groups() if g), None)
        if val and len(val) >= 10 and val not in tracking:
            tracking.append(val)

    amounts = list(dict.fromkeys(m.group() for m in _AMOUNT.finditer(text)))
    dates = list(dict.fromkeys(m.group() for m in _DATE.finditer(text)))
    emails = list(dict.fromkeys(m.group() for m in _EMAIL.finditer(text)))

    phones: list[str] = []
    for m in _PHONE.finditer(text):
        # Suppress email addresses captured by the broad phone pattern
        candidate = m.group().strip()
        if "@" not in candidate and candidate not in phones:
            phones.append(candidate)

    return Entities(
        order_ids=order_ids,
        tracking_numbers=tracking,
        amounts=amounts,
        dates=dates,
        emails=emails,
        phones=phones,
    )
