"""
rules.py — Deterministic rule-based classifier.

This is the DEFAULT backend. It runs with zero API key, zero cost, and
zero network access, making it safe for production systems that cannot
tolerate external API failures or latency.

The scoring approach is intentionally transparent: every decision can
be explained by pointing to the matched keyword and its weight. That
auditability is itself a business feature — you can show a client exactly
why a message was routed a particular way.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from triage.classify.arabic import detect_language, is_arabic, normalise_arabic
from triage.classify.base import Classifier
from triage.classify.lexicons import (
    CATEGORY_THRESHOLD,
    LEXICONS,
    NEGATIVE_WORDS_AR,
    NEGATIVE_WORDS_EN,
    POSITIVE_WORDS_AR,
    POSITIVE_WORDS_EN,
    URGENCY_CRITICAL,
    URGENCY_HIGH,
)
from triage.extract import extract_entities
from triage.models import CATEGORIES, Message, Triage
from triage.reply import draft_reply

logger = logging.getLogger(__name__)

# Compile all patterns once at import time
_COMPILED_LEXICONS: dict[str, list[tuple[re.Pattern, float]]] = {
    cat: [(re.compile(pat, re.IGNORECASE), weight) for pat, weight in pairs]
    for cat, pairs in LEXICONS.items()
}

_CRITICAL_PATTERNS = [re.compile(p, re.IGNORECASE) for p in URGENCY_CRITICAL]
_HIGH_PATTERNS = [re.compile(p, re.IGNORECASE) for p in URGENCY_HIGH]

# Follow-up: repeated contact from same sender raises urgency
_FOLLOWUP_PATTERN = re.compile(
    r"\b(?:follow(?:ing)?\s+up|second\s+email|still\s+no\s+(?:reply|response)|"
    r"متابعة|لم\s+(?:يرد|ترد)\s+احد)\b",
    re.IGNORECASE,
)


def _score_text(text: str, normalised_ar: str) -> dict[str, float]:
    """
    Score the text against every category's lexicon.

    We check both the original text (for English patterns) and the
    Arabic-normalised text (for Arabic patterns) so bilingual messages
    are scored correctly.
    """
    scores: dict[str, float] = {cat: 0.0 for cat in CATEGORIES}
    for cat, patterns in _COMPILED_LEXICONS.items():
        for pattern, weight in patterns:
            if pattern.search(text) or pattern.search(normalised_ar):
                scores[cat] += weight
                logger.debug("Category %s matched pattern %s (+%.1f)", cat, pattern.pattern, weight)
    return scores


def _pick_category(scores: dict[str, float]) -> tuple[str, float]:
    """
    Select the category with the highest score above the threshold.

    Returns (category, confidence). Confidence is a sigmoid-like value
    derived from how much the winner exceeds the threshold relative to
    second place.
    """
    best_cat = max(scores, key=lambda c: scores[c])
    best_score = scores[best_cat]

    if best_score < CATEGORY_THRESHOLD:
        return "other", 0.4

    # Confidence: how far ahead is the winner?
    sorted_scores = sorted(scores.values(), reverse=True)
    second = sorted_scores[1] if len(sorted_scores) > 1 else 0.0
    margin = best_score - second
    # Map margin to 0.5–0.95 range
    confidence = min(0.95, 0.55 + margin * 0.08)
    return best_cat, round(confidence, 3)


def _determine_urgency(text: str, ar_text: str, category: str) -> str:
    """Escalate urgency based on trigger phrases and category."""
    for pat in _CRITICAL_PATTERNS:
        if pat.search(text) or pat.search(ar_text):
            return "critical"

    if _FOLLOWUP_PATTERN.search(text) or _FOLLOWUP_PATTERN.search(ar_text):
        return "high"

    for pat in _HIGH_PATTERNS:
        if pat.search(text) or pat.search(ar_text):
            return "high"

    if category == "complaint":
        return "high"
    if category == "refund_request":
        return "normal"
    if category == "spam":
        return "low"
    return "normal"


def _detect_sentiment(text: str, ar_text: str) -> str:
    """Simple bag-of-words sentiment: negative beats positive."""
    neg = sum(1 for w in NEGATIVE_WORDS_EN if re.search(r"\b" + w + r"\b", text, re.I))
    pos = sum(1 for w in POSITIVE_WORDS_EN if re.search(r"\b" + w + r"\b", text, re.I))
    neg += sum(1 for w in NEGATIVE_WORDS_AR if w in ar_text)
    pos += sum(1 for w in POSITIVE_WORDS_AR if w in ar_text)

    if neg > pos:
        return "negative"
    if pos > neg:
        return "positive"
    return "neutral"


def _build_summary(message: Message, category: str, entities) -> str:
    """Build a one-line summary a human can read at a glance."""
    parts = [f"[{category.replace('_', ' ').title()}]"]

    if entities.order_ids:
        parts.append(f"Order #{entities.order_ids[0]}")
    if entities.amounts:
        parts.append(entities.amounts[0])

    # Add the first 10 words of the subject if it's informative
    subject_words = message.subject.split()[:8]
    if subject_words:
        parts.append(" ".join(subject_words))

    return " | ".join(parts)


class RuleClassifier(Classifier):
    """
    Keyword/regex scoring classifier. Runs entirely offline.

    Designed so every routing decision can be audited by a non-technical
    person: 'this message was routed as a refund request because it
    contained the phrase "I want my money back" (weight 2.5)'.
    """

    def __init__(self, confidence_threshold: float = 0.6) -> None:
        self.confidence_threshold = confidence_threshold

    def classify(self, message: Message) -> Triage:
        try:
            return self._classify_inner(message)
        except Exception as exc:
            logger.exception("RuleClassifier failed on message %s: %s", message.msg_id, exc)
            from triage.models import Entities
            return Triage(
                message=message,
                category="other",
                urgency="normal",
                sentiment="neutral",
                language="unknown",
                entities=Entities(),
                summary="Classification failed — manual review required",
                reply_draft="Thank you for contacting us. We will review your message shortly.",
                confidence=0.0,
                needs_human=True,
                backend="rule",
            )

    def _classify_inner(self, message: Message) -> Triage:
        full_text = f"{message.subject} {message.body}"
        ar_normalised = normalise_arabic(full_text)
        language = detect_language(full_text)

        scores = _score_text(full_text, ar_normalised)
        category, confidence = _pick_category(scores)
        urgency = _determine_urgency(full_text, ar_normalised, category)
        sentiment = _detect_sentiment(full_text, ar_normalised)
        entities = extract_entities(full_text)
        summary = _build_summary(message, category, entities)
        reply = draft_reply(category, language, entities, message)

        needs_human = (
            confidence < self.confidence_threshold
            or urgency == "critical"
        )

        logger.info(
            "Classified msg %s → %s (%.0f%% confidence, %s urgency)",
            message.msg_id, category, confidence * 100, urgency,
        )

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
            backend="rule",
        )
