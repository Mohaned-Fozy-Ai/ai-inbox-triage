"""Tests for inbox adapters — CSV, JSON, EML."""

import json
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from triage.inbox.csv_inbox import CsvInbox
from triage.inbox.json_inbox import JsonInbox
from triage.inbox.eml_inbox import EmlInbox


class TestCsvInbox(unittest.TestCase):

    def _make_csv(self, content: str) -> pathlib.Path:
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        )
        tmp.write(content)
        tmp.close()
        return pathlib.Path(tmp.name)

    def tearDown(self):
        # Clean up temp files
        for attr in ("_tmp_path",):
            if hasattr(self, attr):
                p = getattr(self, attr)
                if p.exists():
                    p.unlink()

    def test_reads_valid_csv(self):
        path = self._make_csv(
            "id,subject,from,date,body\n"
            "001,Test subject,user@test.com,2026-08-12,Hello world\n"
        )
        self._tmp_path = path
        inbox = CsvInbox(path)
        messages = list(inbox.read())
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].msg_id, "001")
        self.assertEqual(messages[0].subject, "Test subject")
        self.assertEqual(messages[0].body, "Hello world")
        self.assertEqual(messages[0].source, "csv")

    def test_missing_required_column_raises(self):
        path = self._make_csv(
            "id,subject,sender,date,body\n"  # 'from' missing
            "001,Test,user@test.com,2026-08-12,Hello\n"
        )
        self._tmp_path = path
        with self.assertRaises(ValueError):
            list(CsvInbox(path).read())

    def test_nonexistent_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            CsvInbox("/nonexistent/path/file.csv")

    def test_multiple_rows(self):
        path = self._make_csv(
            "id,subject,from,date,body\n"
            "001,Subject A,a@test.com,2026-08-12,Body A\n"
            "002,Subject B,b@test.com,2026-08-12,Body B\n"
            "003,Subject C,c@test.com,2026-08-12,Body C\n"
        )
        self._tmp_path = path
        messages = list(CsvInbox(path).read())
        self.assertEqual(len(messages), 3)

    def test_arabic_content_preserved(self):
        path = self._make_csv(
            "id,subject,from,date,body\n"
            "ar1,طلب عاجل,user@test.com,2026-08-12,اين طلبي رقم 12345؟\n"
        )
        self._tmp_path = path
        messages = list(CsvInbox(path).read())
        self.assertEqual(len(messages), 1)
        self.assertIn("اين", messages[0].body)


class TestJsonInbox(unittest.TestCase):

    def _make_json(self, data) -> pathlib.Path:
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        )
        json.dump(data, tmp, ensure_ascii=False)
        tmp.close()
        return pathlib.Path(tmp.name)

    def test_reads_array_format(self):
        path = self._make_json([
            {"id": "j1", "subject": "Test", "from": "a@b.com", "date": "2026-08-12", "body": "Hello"}
        ])
        messages = list(JsonInbox(path).read())
        os.unlink(path)
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].msg_id, "j1")

    def test_reads_messages_key_format(self):
        path = self._make_json({
            "messages": [
                {"id": "j2", "subject": "Hi", "from": "b@c.com", "date": "2026-08-12", "body": "World"}
            ]
        })
        messages = list(JsonInbox(path).read())
        os.unlink(path)
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].msg_id, "j2")

    def test_nonexistent_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            JsonInbox("/nonexistent/path/file.json")

    def test_sender_field_alias(self):
        """Should accept 'sender' as alias for 'from'."""
        path = self._make_json([
            {"id": "j3", "subject": "Test", "sender": "c@d.com", "date": "2026-08-12", "body": "Hi"}
        ])
        messages = list(JsonInbox(path).read())
        os.unlink(path)
        self.assertEqual(messages[0].sender, "c@d.com")


class TestEmlInbox(unittest.TestCase):

    def _make_eml_dir(self, files: dict[str, str]) -> pathlib.Path:
        tmp_dir = pathlib.Path(tempfile.mkdtemp())
        for name, content in files.items():
            (tmp_dir / name).write_text(content, encoding="utf-8")
        return tmp_dir

    def test_reads_simple_eml(self):
        eml_content = (
            "From: test@example.com\n"
            "To: support@store.com\n"
            "Subject: Order inquiry\n"
            "Date: Mon, 11 Aug 2026 10:00:00 +0000\n"
            "MIME-Version: 1.0\n"
            "Content-Type: text/plain; charset=utf-8\n"
            "\n"
            "Hello, where is my order #12345?\n"
        )
        tmp_dir = self._make_eml_dir({"test.eml": eml_content})
        try:
            messages = list(EmlInbox(tmp_dir).read())
            self.assertEqual(len(messages), 1)
            self.assertEqual(messages[0].subject, "Order inquiry")
            self.assertIn("12345", messages[0].body)
            self.assertEqual(messages[0].source, "eml")
        finally:
            import shutil
            shutil.rmtree(tmp_dir)

    def test_strips_quoted_reply(self):
        eml_content = (
            "From: test@example.com\n"
            "Subject: Re: order\n"
            "Date: Mon, 11 Aug 2026 10:00:00 +0000\n"
            "Content-Type: text/plain; charset=utf-8\n"
            "\n"
            "Still waiting for my order.\n"
            "\n"
            "On Aug 5 2026, support@store.com wrote:\n"
            "> We have received your order.\n"
            "> It will be shipped soon.\n"
        )
        tmp_dir = self._make_eml_dir({"reply.eml": eml_content})
        try:
            messages = list(EmlInbox(tmp_dir).read())
            body = messages[0].body
            # Quoted content should be stripped
            self.assertNotIn("> We have received", body)
            self.assertIn("Still waiting", body)
        finally:
            import shutil
            shutil.rmtree(tmp_dir)

    def test_nonexistent_directory_raises(self):
        with self.assertRaises(NotADirectoryError):
            EmlInbox("/nonexistent/directory/")

    def test_empty_directory_returns_no_messages(self):
        tmp_dir = pathlib.Path(tempfile.mkdtemp())
        try:
            messages = list(EmlInbox(tmp_dir).read())
            self.assertEqual(messages, [])
        finally:
            import shutil
            shutil.rmtree(tmp_dir)


if __name__ == "__main__":
    unittest.main()
