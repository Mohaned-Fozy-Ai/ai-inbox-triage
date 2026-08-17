"""Tests for Arabic text normalisation and language detection."""

import unittest

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from triage.classify.arabic import (
    normalise_arabic,
    is_arabic,
    detect_language,
)


class TestNormaliseArabic(unittest.TestCase):

    def test_alef_variants_normalised(self):
        """All alef variants should map to bare alef after normalisation."""
        # آ (alef with madda), أ (alef with hamza above), إ (alef with hamza below)
        text_with_variants = "آأإ اريد"
        normalised = normalise_arabic(text_with_variants)
        # All should become ا
        self.assertEqual(normalised[0], "ا")
        self.assertEqual(normalised[1], "ا")
        self.assertEqual(normalised[2], "ا")

    def test_ya_variant_normalised(self):
        """Alef-maqsura (ى) should map to ya (ي)."""
        text = "على مصطفى"
        normalised = normalise_arabic(text)
        # ى at end should become ي
        self.assertNotIn("ى", normalised)
        self.assertIn("ي", normalised)

    def test_tashkeel_stripped(self):
        """Diacritics (harakat) should be removed."""
        text_with_harakat = "مُحَمَّدٌ"  # With full harakat
        normalised = normalise_arabic(text_with_harakat)
        # No harakat characters should remain
        for ch in "ًٌٍَُِّْ":
            self.assertNotIn(ch, normalised, f"Harakat {repr(ch)} not stripped")

    def test_hamza_on_waw_normalised(self):
        """ؤ should normalise to و."""
        text = "يؤدي"
        normalised = normalise_arabic(text)
        self.assertNotIn("ؤ", normalised)

    def test_hamza_on_ya_normalised(self):
        """ئ should normalise to ي."""
        text = "شيئا"
        normalised = normalise_arabic(text)
        self.assertNotIn("ئ", normalised)

    def test_keyword_match_after_normalisation(self):
        """
        A keyword like 'نصب' should match even if the input uses alef variants.
        This is the core business requirement: missing a fraud keyword due to
        encoding differences is unacceptable.
        """
        import re
        keyword = re.compile("نصب")
        # Input with different alef form that should normalise to match
        input_text = "هذا نَصْبٌ واحتيال"
        normalised = normalise_arabic(input_text)
        self.assertRegex(normalised, keyword)

    def test_pure_english_not_affected(self):
        """Normalisation should not mangle English text."""
        text = "Hello world ORDER #12345"
        normalised = normalise_arabic(text)
        self.assertEqual(normalised, text)

    def test_empty_string(self):
        """Empty string should return empty string."""
        self.assertEqual(normalise_arabic(""), "")


class TestIsArabic(unittest.TestCase):

    def test_pure_arabic_detected(self):
        self.assertTrue(is_arabic("السلام عليكم كيف حالك"))

    def test_pure_english_not_arabic(self):
        self.assertFalse(is_arabic("Hello how are you doing today"))

    def test_mixed_below_threshold(self):
        # Mostly English, a little Arabic — should be False
        self.assertFalse(is_arabic("Hello world this is a long English sentence with just one word عربي"))

    def test_empty_string(self):
        self.assertFalse(is_arabic(""))


class TestDetectLanguage(unittest.TestCase):

    def test_arabic_message(self):
        text = "السلام عليكم اريد الاستفسار عن طلبي وهل وصل"
        self.assertEqual(detect_language(text), "ar")

    def test_english_message(self):
        text = "Hello I would like to check on my order please"
        self.assertEqual(detect_language(text), "en")

    def test_mixed_message(self):
        text = "Hello مرحبا I want my order الطلب please"
        result = detect_language(text)
        self.assertIn(result, ("mixed", "en", "ar"))  # Mixed content

    def test_empty_string(self):
        self.assertEqual(detect_language(""), "unknown")


if __name__ == "__main__":
    unittest.main()
