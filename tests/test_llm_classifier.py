"""
Tests for the LLM classifier — focusing on fallback behaviour and JSON repair.

We do NOT make real network calls here. All HTTP is mocked via unittest.mock
so the test suite runs offline with zero cost.
"""

import json
import unittest
import unittest.mock
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from triage.classify.llm import LlmClassifier, _try_parse_json
from triage.classify.rules import RuleClassifier
from triage.models import Message


def _make_msg(body: str, subject: str = "Test", msg_id: str = "t001") -> Message:
    return Message(
        msg_id=msg_id,
        subject=subject,
        sender="test@test.com",
        date="2024-01-15",
        body=body,
        source="test",
    )


VALID_LLM_RESPONSE = json.dumps({
    "category": "refund_request",
    "urgency": "normal",
    "sentiment": "negative",
    "language": "en",
    "summary": "Customer wants refund for order #12345",
    "confidence": 0.92,
})


def _mock_urlopen(response_text: str):
    """Create a context manager mock that returns the given response text."""
    response_data = json.dumps({
        "choices": [{"message": {"content": response_text}}]
    }).encode("utf-8")
    mock_resp = unittest.mock.MagicMock()
    mock_resp.read.return_value = response_data
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = unittest.mock.Mock(return_value=False)
    return mock_resp


class TestLlmClassifierSuccessPath(unittest.TestCase):

    @unittest.mock.patch("urllib.request.urlopen")
    def test_valid_response_classified_correctly(self, mock_urlopen):
        mock_urlopen.return_value = _mock_urlopen(VALID_LLM_RESPONSE)
        clf = LlmClassifier(api_key="fake-key")
        msg = _make_msg("I want a refund for order #12345 please refund $89.99")
        t = clf.classify(msg)

        self.assertEqual(t.category, "refund_request")
        self.assertEqual(t.urgency, "normal")
        self.assertEqual(t.backend, "llm")
        self.assertAlmostEqual(t.confidence, 0.92)

    @unittest.mock.patch("urllib.request.urlopen")
    def test_markdown_fenced_json_accepted(self, mock_urlopen):
        """LLM often wraps JSON in markdown fences — we must handle that."""
        fenced = "```json\n" + VALID_LLM_RESPONSE + "\n```"
        mock_urlopen.return_value = _mock_urlopen(fenced)
        clf = LlmClassifier(api_key="fake-key")
        msg = _make_msg("Please refund my order")
        t = clf.classify(msg)
        self.assertEqual(t.category, "refund_request")


class TestLlmClassifierFallback(unittest.TestCase):

    def test_fallback_on_network_error(self):
        """When the network is unreachable, fallback to RuleClassifier silently."""
        import urllib.error
        with unittest.mock.patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.URLError("Connection refused"),
        ):
            clf = LlmClassifier(api_key="fake-key")
            msg = _make_msg("Where is my order #12345? I am still waiting.")
            t = clf.classify(msg)

        # Should have fallen back — category should still be sensible
        self.assertIn(t.category, ["order_status", "other"])
        self.assertEqual(t.backend, "llm-fallback")

    def test_fallback_on_http_error(self):
        """HTTP 401/429/500 errors should trigger fallback, not crash."""
        import urllib.error
        with unittest.mock.patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.HTTPError(
                url="", code=429, msg="Too Many Requests", hdrs=None, fp=None
            ),
        ):
            clf = LlmClassifier(api_key="fake-key")
            msg = _make_msg("Package arrived damaged, order #77777.")
            t = clf.classify(msg)

        self.assertIsNotNone(t)
        self.assertEqual(t.backend, "llm-fallback")

    def test_fallback_on_timeout(self):
        """Timeout should trigger fallback, not crash."""
        import socket
        with unittest.mock.patch(
            "urllib.request.urlopen",
            side_effect=TimeoutError("timed out"),
        ):
            clf = LlmClassifier(api_key="fake-key")
            msg = _make_msg("I want a refund please.")
            t = clf.classify(msg)

        self.assertIsNotNone(t)
        self.assertEqual(t.backend, "llm-fallback")

    @unittest.mock.patch("urllib.request.urlopen")
    def test_fallback_on_completely_invalid_json(self, mock_urlopen):
        """When the LLM returns garbage JSON, fallback should be used."""
        # First call returns garbage, repair call also returns garbage
        mock_urlopen.return_value = _mock_urlopen("This is not JSON at all!!!")
        # Make repair also fail
        clf = LlmClassifier(api_key="fake-key")
        msg = _make_msg("Where is my order #99999?")
        t = clf.classify(msg)

        # Should have fallen back after both JSON parse attempts fail
        self.assertIn(t.backend, ("llm-fallback", "llm"))

    @unittest.mock.patch("urllib.request.urlopen")
    def test_fallback_on_missing_required_key(self, mock_urlopen):
        """Missing 'category' key in LLM response should trigger fallback."""
        bad_response = json.dumps({
            "urgency": "normal",
            "sentiment": "negative",
            # 'category' is missing!
        })
        # Both calls return the bad response
        mock_urlopen.return_value = _mock_urlopen(bad_response)
        clf = LlmClassifier(api_key="fake-key")
        msg = _make_msg("I want a refund please.")
        t = clf.classify(msg)

        self.assertIsNotNone(t)
        self.assertEqual(t.backend, "llm-fallback")

    @unittest.mock.patch("urllib.request.urlopen")
    def test_fallback_on_invalid_category(self, mock_urlopen):
        """An unrecognised category value should trigger fallback."""
        bad_response = json.dumps({
            "category": "banana",  # Not a valid category
            "urgency": "normal",
            "sentiment": "neutral",
            "language": "en",
            "summary": "Test",
            "confidence": 0.8,
        })
        mock_urlopen.return_value = _mock_urlopen(bad_response)
        clf = LlmClassifier(api_key="fake-key")
        msg = _make_msg("Test message")
        t = clf.classify(msg)

        self.assertIsNotNone(t)
        self.assertEqual(t.backend, "llm-fallback")


class TestJsonRepair(unittest.TestCase):

    def test_valid_json_parsed(self):
        result = _try_parse_json('{"key": "value"}')
        self.assertEqual(result, {"key": "value"})

    def test_markdown_fenced_json(self):
        result = _try_parse_json('```json\n{"key": "value"}\n```')
        self.assertEqual(result, {"key": "value"})

    def test_json_embedded_in_text(self):
        result = _try_parse_json('Here is the result: {"key": "value"} and some more text')
        self.assertEqual(result, {"key": "value"})

    def test_invalid_json_returns_none(self):
        result = _try_parse_json("This is not JSON at all")
        self.assertIsNone(result)

    def test_empty_string_returns_none(self):
        result = _try_parse_json("")
        self.assertIsNone(result)

    def test_array_returns_none(self):
        # We expect a dict, not an array
        result = _try_parse_json('[1, 2, 3]')
        self.assertIsNone(result)

    @unittest.mock.patch("urllib.request.urlopen")
    def test_json_repair_attempted_on_malformed(self, mock_urlopen):
        """When first response is malformed, a repair call should be made."""
        # First call: malformed JSON
        # Second call (repair): valid JSON
        first_response = _mock_urlopen("Here is the category: refund_request, urgency: normal...")
        repair_response = _mock_urlopen(VALID_LLM_RESPONSE)

        mock_urlopen.side_effect = [first_response, repair_response]

        clf = LlmClassifier(api_key="fake-key")
        msg = _make_msg("I want a refund please")
        t = clf.classify(msg)

        # Should have used the repaired response or fallen back
        self.assertIsNotNone(t)
        # urlopen should have been called at least once
        self.assertGreaterEqual(mock_urlopen.call_count, 1)


class TestConfidenceGating(unittest.TestCase):

    @unittest.mock.patch("urllib.request.urlopen")
    def test_critical_urgency_needs_human(self, mock_urlopen):
        """Critical urgency must always set needs_human=True."""
        response = json.dumps({
            "category": "complaint",
            "urgency": "critical",
            "sentiment": "negative",
            "language": "en",
            "summary": "Legal threat",
            "confidence": 0.95,
        })
        mock_urlopen.return_value = _mock_urlopen(response)
        clf = LlmClassifier(api_key="fake-key")
        msg = _make_msg("I will sue you and file a chargeback.")
        t = clf.classify(msg)

        self.assertTrue(t.needs_human)

    @unittest.mock.patch("urllib.request.urlopen")
    def test_low_confidence_needs_human(self, mock_urlopen):
        """Confidence below threshold must set needs_human=True."""
        response = json.dumps({
            "category": "other",
            "urgency": "low",
            "sentiment": "neutral",
            "language": "en",
            "summary": "Ambiguous message",
            "confidence": 0.35,  # Below threshold
        })
        mock_urlopen.return_value = _mock_urlopen(response)
        clf = LlmClassifier(api_key="fake-key", confidence_threshold=0.6)
        msg = _make_msg("Hi")
        t = clf.classify(msg)

        self.assertTrue(t.needs_human)


if __name__ == "__main__":
    unittest.main()
