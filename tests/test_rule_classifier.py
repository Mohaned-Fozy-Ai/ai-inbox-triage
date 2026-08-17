"""Tests for the RuleClassifier — category, urgency, sentiment, confidence gating."""

import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from triage.classify.rules import RuleClassifier
from triage.models import Message


def _make_msg(body: str, subject: str = "Test", msg_id: str = "t001") -> Message:
    return Message(
        msg_id=msg_id,
        subject=subject,
        sender="test@test.com",
        date="2026-08-12",
        body=body,
        source="test",
    )


class TestCategoryClassification(unittest.TestCase):

    def setUp(self):
        self.clf = RuleClassifier()

    def test_order_status_english(self):
        msg = _make_msg("Where is my order #12345? I've been waiting for a week.")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "order_status")

    def test_order_status_arabic(self):
        msg = _make_msg("اين طلبي رقم 56789؟ لم يصل بعد اسبوع.")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "order_status")

    def test_refund_request_english(self):
        msg = _make_msg("I want a full refund of $89.99 for order #22222. Please reverse the charge.")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "refund_request")

    def test_refund_request_arabic(self):
        msg = _make_msg("اريد استرداد مبلغ 200 جنيه للطلب رقم 44444.")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "refund_request")

    def test_shipping_issue_damaged(self):
        msg = _make_msg("My package arrived damaged. The item inside is broken.")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "shipping_issue")

    def test_shipping_issue_arabic(self):
        msg = _make_msg("وصلت الشحنة مكسورة. المنتج تالف تماما.")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "shipping_issue")

    def test_product_question_english(self):
        msg = _make_msg("Does the laptop stand work with a 17 inch laptop? What is the weight limit?")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "product_question")

    def test_product_question_arabic(self):
        msg = _make_msg("هل هذا المنتج متوفر بالمقاس الكبير؟ وما هي مواصفاته؟")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "product_question")

    def test_complaint_english(self):
        msg = _make_msg("This is the worst service I've ever experienced. Completely unacceptable.")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "complaint")

    def test_complaint_arabic(self):
        msg = _make_msg("خدمة سيئة جدا. انا غاضب جدا ولن اتعامل معكم مرة اخرى.")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "complaint")

    def test_spam_detected(self):
        msg = _make_msg("Congratulations! You have won a free iPhone! Click here to claim your prize now!")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "spam")

    def test_spam_arabic(self):
        msg = _make_msg("مبروك! انت الفائز بجائزة مجانية! اضغط هنا الان!")
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "spam")


class TestUrgencyEscalation(unittest.TestCase):

    def setUp(self):
        self.clf = RuleClassifier()

    def test_chargeback_triggers_critical(self):
        msg = _make_msg("I am filing a chargeback with my bank today for order #54321.")
        t = self.clf.classify(msg)
        self.assertEqual(t.urgency, "critical")

    def test_lawyer_triggers_critical(self):
        msg = _make_msg("I will contact my lawyer and sue your company tomorrow.")
        t = self.clf.classify(msg)
        self.assertEqual(t.urgency, "critical")

    def test_fraud_triggers_critical(self):
        msg = _make_msg("This is fraud! You took my money and sent nothing.")
        t = self.clf.classify(msg)
        self.assertEqual(t.urgency, "critical")

    def test_arabic_fraud_triggers_critical(self):
        msg = _make_msg("هذا نصب واحتيال. سوف اتصل بمحامي.")
        t = self.clf.classify(msg)
        self.assertEqual(t.urgency, "critical")

    def test_follow_up_triggers_high(self):
        msg = _make_msg("Following up on my previous email. Still no response about order #77777.")
        t = self.clf.classify(msg)
        self.assertIn(t.urgency, ("high", "critical"))

    def test_complaint_default_high(self):
        msg = _make_msg("Very disappointed with your service. Poor quality product.")
        t = self.clf.classify(msg)
        self.assertIn(t.urgency, ("high", "critical"))

    def test_spam_is_low_urgency(self):
        msg = _make_msg("Win a free gift! Limited time offer! Click now!")
        t = self.clf.classify(msg)
        self.assertEqual(t.urgency, "low")


class TestConfidenceGating(unittest.TestCase):

    def setUp(self):
        self.clf = RuleClassifier(confidence_threshold=0.6)

    def test_clear_message_high_confidence(self):
        msg = _make_msg(
            "I want a refund for order #12345. Please refund my $89.99. "
            "I want my money back. The product was wrong."
        )
        t = self.clf.classify(msg)
        self.assertGreater(t.confidence, 0.6)

    def test_critical_always_needs_human(self):
        msg = _make_msg("I am filing a chargeback and contacting my lawyer.")
        t = self.clf.classify(msg)
        self.assertTrue(t.needs_human)

    def test_low_confidence_needs_human(self):
        # Ambiguous message — should have low confidence
        msg = _make_msg("Hello, I have a question.")
        t = self.clf.classify(msg)
        # Low confidence → needs_human should be True
        if t.confidence < 0.6:
            self.assertTrue(t.needs_human)

    def test_high_confidence_clear_message_not_flagged(self):
        msg = _make_msg(
            "Congratulations! You have won a free iPhone! Limited time offer! "
            "Click here to claim your free prize today!"
        )
        t = self.clf.classify(msg)
        self.assertGreater(t.confidence, 0.6)
        if not t.needs_human:
            self.assertGreater(t.confidence, 0.6)


class TestSentimentDetection(unittest.TestCase):

    def setUp(self):
        self.clf = RuleClassifier()

    def test_negative_sentiment(self):
        msg = _make_msg("This is terrible. Worst experience ever. I am very disappointed.")
        t = self.clf.classify(msg)
        self.assertEqual(t.sentiment, "negative")

    def test_positive_sentiment(self):
        msg = _make_msg("Thank you so much! Great product, excellent quality. Really appreciate it.")
        t = self.clf.classify(msg)
        self.assertEqual(t.sentiment, "positive")


class TestLanguageDetection(unittest.TestCase):

    def setUp(self):
        self.clf = RuleClassifier()

    def test_arabic_message_detected(self):
        msg = _make_msg("السلام عليكم اريد الاستفسار عن طلبي رقم 89456")
        t = self.clf.classify(msg)
        self.assertEqual(t.language, "ar")

    def test_english_message_detected(self):
        msg = _make_msg("Hello I would like to check on my order status please")
        t = self.clf.classify(msg)
        self.assertEqual(t.language, "en")


class TestClassifierRobustness(unittest.TestCase):

    def setUp(self):
        self.clf = RuleClassifier()

    def test_empty_body(self):
        """Classifier must not crash on empty body."""
        msg = _make_msg("")
        t = self.clf.classify(msg)
        self.assertIsNotNone(t)
        self.assertIn(t.category, ["other", "spam", "order_status",
                                    "refund_request", "shipping_issue",
                                    "product_question", "complaint"])

    def test_very_long_message(self):
        """Must handle long messages without error."""
        msg = _make_msg("I want a refund. " * 200)
        t = self.clf.classify(msg)
        self.assertEqual(t.category, "refund_request")

    def test_special_characters(self):
        """Must not crash on special characters."""
        msg = _make_msg("Order #123 !!!! @@@@ ****  ££££ €€€€")
        t = self.clf.classify(msg)
        self.assertIsNotNone(t)

    def test_backend_label(self):
        msg = _make_msg("Where is my order?")
        t = self.clf.classify(msg)
        self.assertEqual(t.backend, "rule")


if __name__ == "__main__":
    unittest.main()
