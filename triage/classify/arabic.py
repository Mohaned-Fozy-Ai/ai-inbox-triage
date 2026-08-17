"""
arabic.py — Arabic text normalisation utilities.

Before keyword matching, Arabic text must be normalised because the same
word can be spelled at least three ways (alef variants, ya/alef-maqsura,
hamza, tashkeel diacritics). Skipping this step causes misses on ~30% of
Arabic messages in practice.

References:
  - Unicode Standard, Arabic block U+0600–U+06FF
  - Common Egyptian/Gulf dialect spelling variations
"""

from __future__ import annotations

import re
import unicodedata

# Alef variants → bare alef
_ALEF_VARIANTS = str.maketrans("آأإٱ", "اااا")

# Ya variants → ya (U+064A)
_YA_VARIANTS = str.maketrans("ى", "ي")

# Hamza variants on waw/ya → bare consonant
_HAMZA_VARIANTS = str.maketrans("ؤئ", "وي")

# Tashkeel (harakat) range: U+064B – U+065F plus tatweel (U+0640)
_TASHKEEL = re.compile(r"[ً-ٟـ]")


def normalise_arabic(text: str) -> str:
    """
    Normalise Arabic text for robust keyword matching.

    Steps:
      1. Unicode NFC decomposition (catches pre-composed forms)
      2. Strip tashkeel (diacritics) — writers use them inconsistently
      3. Unify alef variants (آأإٱ → ا)
      4. Unify ya variants (ى → ي)
      5. Unify hamza-on-carrier variants (ؤئ → وي)
    """
    text = unicodedata.normalize("NFC", text)
    text = _TASHKEEL.sub("", text)
    text = text.translate(_ALEF_VARIANTS)
    text = text.translate(_YA_VARIANTS)
    text = text.translate(_HAMZA_VARIANTS)
    return text


def is_arabic(text: str) -> bool:
    """
    Return True when the text contains a meaningful amount of Arabic script.

    Uses a 15% threshold so a message that is mostly English but contains
    an Arabic product name does not get mis-labelled.
    """
    total = len(text.replace(" ", ""))
    if total == 0:
        return False
    arabic_chars = sum(1 for ch in text if "؀" <= ch <= "ۿ")
    return (arabic_chars / total) >= 0.15


def detect_language(text: str) -> str:
    """Return 'ar', 'en', 'mixed', or 'unknown'."""
    total = len(text.replace(" ", ""))
    if total == 0:
        return "unknown"
    arabic_chars = sum(1 for ch in text if "؀" <= ch <= "ۿ")
    latin_chars = sum(1 for ch in text if ch.isalpha() and ord(ch) < 0x0250)
    ar_ratio = arabic_chars / total
    la_ratio = latin_chars / total
    if ar_ratio >= 0.6:
        return "ar"
    if la_ratio >= 0.6:
        return "en"
    if ar_ratio >= 0.1 and la_ratio >= 0.1:
        return "mixed"
    return "unknown"
