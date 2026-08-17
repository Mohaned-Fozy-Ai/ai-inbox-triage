"""
eml_inbox.py — Parses raw .eml files using only the stdlib email module.

Businesses often forward problematic customer emails directly to a processing
folder. This adapter reads every .eml in a directory, extracts the plain-text
body, and strips quoted replies and common signature blocks — so the classifier
only sees the new content, not the noise.
"""

from __future__ import annotations

import email as stdlib_email
import email.policy
import email.utils
import logging
import pathlib
import re
from typing import Iterator

from triage.inbox.base import InboxReader
from triage.models import Message

logger = logging.getLogger(__name__)

# Lines that mark the start of quoted replies or signatures.
_QUOTE_PATTERNS = re.compile(
    r"^("
    r"On .+wrote:"
    r"|From: .+"
    r"|_{3,}"   # signature divider
    r"|-{3,}"   # quoted reply divider
    r"|>+ "     # inline quote
    r"|--\s*$"  # email signature marker
    r")",
    re.MULTILINE | re.IGNORECASE,
)


def _strip_reply_and_signature(text: str) -> str:
    """
    Remove quoted replies and signature blocks from email body text.

    Looks for the first line that matches a known quote/signature marker and
    truncates there, because everything after is old thread noise.
    """
    match = _QUOTE_PATTERNS.search(text)
    if match:
        text = text[: match.start()]
    return text.strip()


def _extract_plain_body(msg: stdlib_email.message.Message) -> str:
    """Walk a MIME message and return the first plain-text part."""
    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            disp = str(part.get("Content-Disposition", ""))
            if ct == "text/plain" and "attachment" not in disp:
                charset = part.get_content_charset() or "utf-8"
                try:
                    payload = part.get_payload(decode=True)
                    if payload:
                        return payload.decode(charset, errors="replace")
                except (LookupError, UnicodeDecodeError) as exc:
                    logger.warning("Could not decode part: %s", exc)
        return ""
    else:
        charset = msg.get_content_charset() or "utf-8"
        payload = msg.get_payload(decode=True)
        if payload:
            return payload.decode(charset, errors="replace")
        return str(msg.get_payload() or "")


class EmlInbox(InboxReader):
    """Read all .eml files from a directory."""

    def __init__(self, directory: str | pathlib.Path) -> None:
        self.directory = pathlib.Path(directory)
        if not self.directory.is_dir():
            raise NotADirectoryError(f"EML inbox directory not found: {self.directory}")

    def read(self) -> Iterator[Message]:
        eml_files = sorted(self.directory.glob("*.eml"))
        if not eml_files:
            logger.warning("No .eml files found in %s", self.directory)

        for eml_path in eml_files:
            try:
                yield self._parse_eml(eml_path)
            except Exception as exc:
                logger.error("Failed to parse %s: %s", eml_path, exc)

    def _parse_eml(self, path: pathlib.Path) -> Message:
        raw_bytes = path.read_bytes()
        msg = stdlib_email.message_from_bytes(
            raw_bytes,
            policy=email.policy.compat32,
        )

        subject = str(msg.get("Subject", "") or "")
        sender = str(msg.get("From", "") or "")
        date_raw = str(msg.get("Date", "") or "")

        # Normalise date to ISO-8601 when possible
        try:
            parsed_date = email.utils.parsedate_to_datetime(date_raw)
            date = parsed_date.isoformat()
        except Exception:
            date = date_raw

        body_raw = _extract_plain_body(msg)
        body_clean = _strip_reply_and_signature(body_raw)

        msg_id = path.stem  # use filename as ID

        logger.debug("EML: loaded %s from %s", msg_id, path)
        return Message(
            msg_id=msg_id,
            subject=subject,
            sender=sender,
            date=date,
            body=body_clean,
            source="eml",
            raw=body_raw,
        )
