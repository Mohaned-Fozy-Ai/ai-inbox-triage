"""Tests for output renderers — CSV, Markdown, HTML."""

import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from triage.models import Message, Triage, Entities
from triage.render.csv_writer import write_csv
from triage.render.md_writer import write_markdown
from triage.render.html_writer import write_html


def _make_triage(
    msg_id: str = "t1",
    category: str = "order_status",
    urgency: str = "normal",
    sentiment: str = "neutral",
    language: str = "en",
    body: str = "Where is my order?",
    needs_human: bool = False,
    subject: str = "Test subject",
    sender: str = "user@test.com",
    summary: str = "Test summary",
    reply_draft: str = "Thank you for contacting us.",
) -> Triage:
    msg = Message(
        msg_id=msg_id,
        subject=subject,
        sender=sender,
        date="2026-08-12",
        body=body,
        source="test",
    )
    return Triage(
        message=msg,
        category=category,
        urgency=urgency,
        sentiment=sentiment,
        language=language,
        entities=Entities(order_ids=["12345"], amounts=["$89.99"]),
        summary=summary,
        reply_draft=reply_draft,
        confidence=0.85,
        needs_human=needs_human,
        backend="rule",
    )


class TestCsvWriter(unittest.TestCase):

    def test_writes_csv_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "out.csv"
            count = write_csv([_make_triage()], path)
            self.assertEqual(count, 1)
            self.assertTrue(path.exists())

    def test_csv_has_correct_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "out.csv"
            write_csv([_make_triage()], path)
            content = path.read_text(encoding="utf-8")
            self.assertIn("category", content)
            self.assertIn("urgency", content)
            self.assertIn("confidence", content)
            self.assertIn("needs_human", content)

    def test_multiple_rows_written(self):
        records = [_make_triage(msg_id=f"t{i}") for i in range(5)]
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "out.csv"
            count = write_csv(records, path)
            self.assertEqual(count, 5)

    def test_arabic_content_preserved_in_csv(self):
        t = _make_triage(body="اين طلبي؟", language="ar")
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "out.csv"
            write_csv([t], path)
            content = path.read_text(encoding="utf-8")
            self.assertIn("ar", content)


class TestMarkdownWriter(unittest.TestCase):

    def test_writes_markdown_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "worklist.md"
            write_markdown([_make_triage()], path)
            self.assertTrue(path.exists())

    def test_markdown_contains_urgency_sections(self):
        records = [
            _make_triage(urgency="critical", needs_human=True),
            _make_triage(urgency="normal"),
            _make_triage(urgency="low"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "worklist.md"
            write_markdown(records, path)
            content = path.read_text(encoding="utf-8")
            self.assertIn("CRITICAL", content)
            self.assertIn("NORMAL", content)

    def test_needs_human_flagged_in_markdown(self):
        t = _make_triage(needs_human=True)
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "worklist.md"
            write_markdown([t], path)
            content = path.read_text(encoding="utf-8")
            self.assertIn("NEEDS HUMAN", content)


class TestHtmlWriter(unittest.TestCase):

    def test_writes_html_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "worklist.html"
            write_html([_make_triage()], path)
            self.assertTrue(path.exists())

    def test_html_is_valid_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "worklist.html"
            write_html([_make_triage()], path)
            content = path.read_text(encoding="utf-8")
            self.assertIn("<!DOCTYPE html>", content)
            self.assertIn("</html>", content)
            self.assertIn("<style>", content)

    def test_arabic_gets_rtl_attribute(self):
        t = _make_triage(language="ar", body="اين طلبي؟")
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "worklist.html"
            write_html([t], path)
            content = path.read_text(encoding="utf-8")
            self.assertIn('dir="rtl"', content)

    def test_english_no_rtl_attribute_in_body(self):
        t = _make_triage(language="en", body="Where is my order?")
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "worklist.html"
            write_html([t], path)
            content = path.read_text(encoding="utf-8")
            # Should have NO rtl divs for pure English content
            # (the dir="rtl" attribute should only appear for Arabic content)
            # Count rtl occurrences
            rtl_count = content.count('dir="rtl"')
            self.assertEqual(rtl_count, 0)

    def test_html_escapes_special_chars(self):
        t = _make_triage(body='<script>alert("xss")</script>')
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "worklist.html"
            write_html([t], path)
            content = path.read_text(encoding="utf-8")
            # XSS should be escaped
            self.assertNotIn("<script>", content)

    def test_html_escaping_in_all_message_fields(self):
        """Every piece of message-derived text must be HTML-escaped.

        A subject line of '<script>alert(1)</script>' must appear as visible
        escaped text in the output, not as an executable tag or a layout break.
        Covers: subject, sender, summary, reply_draft, and body-derived paths.
        """
        payload = '<script>alert(1)</script>'
        t = _make_triage(
            subject=payload,
            sender=f'evil@<b>attacker</b>.com',
            summary=payload,
            reply_draft=payload,
            body=payload,
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "worklist.html"
            write_html([t], path)
            content = path.read_text(encoding="utf-8")

        # No unescaped <script> tag should exist outside the <style> block
        # (the CSS block is safe; strip it for the check)
        body_section = content.split('</style>')[-1]
        self.assertNotIn('<script>', body_section,
                         "Unescaped <script> found — XSS vector not escaped")
        self.assertNotIn('<b>attacker</b>', body_section,
                         "Unescaped <b> in sender — HTML injection not escaped")
        # The escaped form should be present (proves content was rendered)
        self.assertIn('&lt;script&gt;', body_section,
                      "Escaped form of <script> not found — content may be missing")

    def test_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "nested" / "dir" / "worklist.html"
            write_html([_make_triage()], path)
            self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
