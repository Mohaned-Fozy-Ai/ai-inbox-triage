"""
llm.py — LLM-backed classifier using any OpenAI-compatible endpoint.

Business problem: the rule classifier is fast and free but cannot reason
about context the way a language model can. This backend sends each
message to a chat completions endpoint and requests structured JSON.

Resilience is the primary design concern:
  1. All network calls time out (configurable, default 15 s).
  2. If the model returns malformed JSON, we attempt one repair using the
     model itself before giving up.
  3. If anything fails (network, timeout, bad schema, missing key) we
     fall back to the RuleClassifier silently. The batch never stops.
  4. We log an estimated token/cost line after every call so the operator
     can track spend without calling the billing API.

No third-party libraries used — only urllib.request from the stdlib.
"""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.request
from typing import Optional

from triage.classify.arabic import detect_language
from triage.classify.base import Classifier
from triage.classify.rules import RuleClassifier
from triage.extract import extract_entities
from triage.models import CATEGORIES, URGENCIES, Entities, Message, Triage
from triage.reply import draft_reply

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a customer-support triage assistant. Analyse the message and return
ONLY a JSON object with these exact keys (no extra text, no markdown):

{
  "category": "<one of: order_status | refund_request | shipping_issue | product_question | complaint | spam | other>",
  "urgency": "<one of: low | normal | high | critical>",
  "sentiment": "<one of: positive | neutral | negative>",
  "language": "<one of: en | ar | mixed | unknown>",
  "summary": "<one-line summary, max 120 chars>",
  "confidence": <float 0.0–1.0>
}

Rules:
- Set urgency=critical if the message contains legal threats, chargeback, fraud allegations.
- Set urgency=high for follow-ups, urgent language, or complaints.
- confidence reflects how certain you are; use < 0.6 when the message is ambiguous.
"""


def _estimate_tokens(text: str) -> int:
    """Rough token estimate: 1 token ≈ 4 chars (English) or 2 chars (Arabic)."""
    return max(1, len(text) // 3)


class LlmClassifier(Classifier):
    """
    OpenAI-compatible chat completions classifier with automatic fallback.

    Parameters
    ----------
    base_url:
        API endpoint. Defaults to OPENAI_BASE_URL env var or
        'https://api.openai.com/v1'.
    model:
        Model name. Defaults to OPENAI_MODEL env var or 'gpt-4o-mini'.
    api_key:
        API key. Defaults to OPENAI_API_KEY env var.
    timeout:
        HTTP timeout in seconds. Default 15.
    confidence_threshold:
        Triage records below this are flagged needs_human=True.
    fallback:
        Classifier to use when the LLM call fails. Default: RuleClassifier.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: int = 15,
        confidence_threshold: float = 0.6,
        fallback: Optional[Classifier] = None,
    ) -> None:
        self.base_url = (
            base_url
            or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        ).rstrip("/")
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.timeout = timeout
        self.confidence_threshold = confidence_threshold
        self.fallback = fallback or RuleClassifier(confidence_threshold)

    def classify(self, message: Message) -> Triage:
        try:
            return self._classify_with_llm(message)
        except Exception as exc:
            logger.warning(
                "LLM backend failed for message %s (%s: %s) — falling back to RuleClassifier",
                message.msg_id,
                type(exc).__name__,
                exc,
            )
            result = self.fallback.classify(message)
            # Mark that this record came through fallback
            return Triage(
                message=result.message,
                category=result.category,
                urgency=result.urgency,
                sentiment=result.sentiment,
                language=result.language,
                entities=result.entities,
                summary=result.summary,
                reply_draft=result.reply_draft,
                confidence=result.confidence,
                needs_human=result.needs_human,
                backend="llm-fallback",
            )

    def _classify_with_llm(self, message: Message) -> Triage:
        user_content = (
            f"Subject: {message.subject}\n"
            f"From: {message.sender}\n\n"
            f"{message.body}"
        )

        t0 = time.monotonic()
        raw_response = self._call_api(user_content)
        elapsed = time.monotonic() - t0

        # Attempt to parse; if malformed, try one repair
        parsed = self._parse_with_repair(raw_response, user_content)
        if parsed is None:
            raise ValueError("LLM returned invalid JSON after repair attempt")

        # Log cost estimate
        input_tokens = _estimate_tokens(_SYSTEM_PROMPT + user_content)
        output_tokens = _estimate_tokens(raw_response)
        logger.info(
            "LLM: msg=%s model=%s tokens≈%d+%d elapsed=%.2fs",
            message.msg_id, self.model,
            input_tokens, output_tokens, elapsed,
        )

        return self._build_triage(message, parsed)

    def _call_api(self, user_content: str) -> str:
        """
        Make the HTTP request and return the content string.
        Raises on any network or HTTP error.
        """
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.1,
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"HTTP {exc.code}: {exc.reason}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Network error: {exc.reason}") from exc

        return data["choices"][0]["message"]["content"]

    def _parse_with_repair(
        self, raw: str, original_user_content: str
    ) -> Optional[dict]:
        """
        Try to parse JSON. On failure, call the model once more asking it
        to fix the JSON. Return None if both attempts fail.
        """
        parsed = _try_parse_json(raw)
        if parsed is not None:
            return parsed

        logger.warning("LLM returned malformed JSON; attempting repair")
        repair_content = (
            f"The following is not valid JSON. Fix it and return ONLY valid JSON:\n\n{raw}"
        )
        try:
            repaired_raw = self._call_api(repair_content)
            return _try_parse_json(repaired_raw)
        except Exception as exc:
            logger.warning("JSON repair attempt failed: %s", exc)
            return None

    def _build_triage(self, message: Message, parsed: dict) -> Triage:
        """Validate parsed LLM output and construct a Triage record."""
        try:
            category = parsed["category"]
            if category not in CATEGORIES:
                raise ValueError(f"Unknown category: {category!r}")

            urgency = parsed["urgency"]
            if urgency not in URGENCIES:
                raise ValueError(f"Unknown urgency: {urgency!r}")

            sentiment = parsed.get("sentiment", "neutral")
            language = parsed.get("language", detect_language(message.body))
            summary = str(parsed.get("summary", ""))[:200]
            confidence = float(parsed.get("confidence", 0.5))
            confidence = max(0.0, min(1.0, confidence))

        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError(f"Schema validation failed: {exc}") from exc

        entities = extract_entities(f"{message.subject} {message.body}")
        reply = draft_reply(category, language, entities, message)
        needs_human = confidence < self.confidence_threshold or urgency == "critical"

        return Triage(
            message=message,
            category=category,
            urgency=urgency,
            sentiment=sentiment,
            language=language,
            entities=entities,
            summary=summary,
            reply_draft=reply,
            confidence=confidence,
            needs_human=needs_human,
            backend="llm",
        )


def _try_parse_json(text: str) -> Optional[dict]:
    """Try to extract and parse a JSON object from text. Returns None on failure."""
    text = text.strip()
    # Strip markdown code fences if present
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
    try:
        result = json.loads(text)
        return result if isinstance(result, dict) else None
    except json.JSONDecodeError:
        # Try to find a JSON object within the text
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            try:
                result = json.loads(text[start : end + 1])
                return result if isinstance(result, dict) else None
            except json.JSONDecodeError:
                return None
        return None
