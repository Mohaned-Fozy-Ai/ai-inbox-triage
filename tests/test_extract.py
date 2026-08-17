"""Tests for entity extraction — order IDs, tracking, amounts, etc."""

import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from triage.extract import extract_entities


class TestOrderIdExtraction(unittest.TestCase):

    def test_order_id_with_hash(self):
        entities = extract_entities("My order #78234 has not arrived yet.")
        self.assertIn("78234", entities.order_ids)

    def test_order_id_with_word_order(self):
        entities = extract_entities("Please check order number 45123 for me.")
        self.assertIn("45123", entities.order_ids)

    def test_order_id_with_prefix(self):
        entities = extract_entities("Order ID: 90001 was placed last week.")
        self.assertIn("90001", entities.order_ids)

    def test_no_order_id(self):
        entities = extract_entities("Hello, I have a general question about your store.")
        self.assertEqual(entities.order_ids, [])

    def test_multiple_order_ids_deduplicated(self):
        entities = extract_entities("Order #11111 and order #11111 are the same.")
        self.assertEqual(entities.order_ids.count("11111"), 1)

    def test_arabic_order_reference(self):
        entities = extract_entities("رقم الطلب 89456 لم يصل بعد")
        self.assertIn("89456", entities.order_ids)


class TestAmountExtraction(unittest.TestCase):

    def test_dollar_amount(self):
        entities = extract_entities("I paid $89.99 for this product.")
        self.assertTrue(any("89.99" in a or "$89" in a for a in entities.amounts))

    def test_egp_amount(self):
        entities = extract_entities("دفعت 250 جنيه للطلب.")
        self.assertTrue(len(entities.amounts) > 0)

    def test_usd_amount(self):
        entities = extract_entities("The order was USD 120.00.")
        self.assertTrue(len(entities.amounts) > 0)

    def test_no_amount(self):
        entities = extract_entities("When will my order arrive?")
        self.assertEqual(entities.amounts, [])


class TestEmailExtraction(unittest.TestCase):

    def test_email_in_body(self):
        entities = extract_entities("Please contact me at john.doe@example.com for updates.")
        self.assertIn("john.doe@example.com", entities.emails)

    def test_no_email(self):
        entities = extract_entities("I have a question about my order.")
        self.assertEqual(entities.emails, [])

    def test_multiple_emails(self):
        entities = extract_entities(
            "Forward to alice@a.com and bob@b.com for review."
        )
        self.assertEqual(len(entities.emails), 2)


class TestPhoneExtraction(unittest.TestCase):

    def test_egyptian_mobile(self):
        entities = extract_entities("Call me on 01012345678 please.")
        self.assertTrue(any("01012345678" in p for p in entities.phones))

    def test_international_phone(self):
        entities = extract_entities("My number is +44 7700 900123.")
        self.assertTrue(len(entities.phones) > 0)

    def test_email_not_captured_as_phone(self):
        entities = extract_entities("My email is test@example.com")
        # The email address should not appear in phones
        for phone in entities.phones:
            self.assertNotIn("@", phone)


class TestTrackingExtraction(unittest.TestCase):

    def test_ups_tracking(self):
        entities = extract_entities("UPS tracking: 1Z999AA10123456784")
        self.assertTrue(any("1Z" in t for t in entities.tracking_numbers))

    def test_no_tracking(self):
        entities = extract_entities("I have a question about your return policy.")
        # Short numbers should not be captured as tracking
        # (tracking requires >= 10 digits)
        for t in entities.tracking_numbers:
            self.assertGreaterEqual(len(t), 10)


class TestDateExtraction(unittest.TestCase):

    def test_iso_date(self):
        entities = extract_entities("I placed the order on 2024-01-15.")
        self.assertIn("2024-01-15", entities.dates)

    def test_written_date(self):
        entities = extract_entities("I ordered on January 10, 2024.")
        self.assertTrue(len(entities.dates) > 0)

    def test_slash_date(self):
        entities = extract_entities("Order placed 15/01/2024.")
        self.assertTrue(len(entities.dates) > 0)


if __name__ == "__main__":
    unittest.main()
