"""Spelling-insensitive comparison for old, informal and poetic spellings."""

import re

_FOLD = str.maketrans({"ी": "ि", "ू": "ु", "ई": "इ", "ऊ": "उ", "ँ": "ं", "ऱ": "र", "़": None})
# Nukta letters that exist as single code points.
_NUKTA = {
    0x0958: "क", 0x0959: "ख", 0x095A: "ग", 0x095B: "ज",
    0x095C: "ड", 0x095D: "ढ", 0x095E: "फ", 0x095F: "य",
}


def fold(text: str) -> str:
    """Reduce a word to what stays the same across its usual spellings.

    Ignores इ/उ length (अजुन, अजून), the old anusvara after a vowel sign
    (करूं), nukta (ग़ज़ल) and र for ऋ (ह्रदय). Never changes consonants.
    """
    text = text.translate(_NUKTA).replace("श्र्व", "श्व")
    text = text.replace("ह्र", "हृ").replace("्रु", "ृ").replace("्रू", "ृ")
    return re.sub(r"(?<=[ािीुूेैोौ])ं", "", text.translate(_FOLD))


def _without_length(text: str) -> str:
    return re.sub(r"(?<=[ािीुूेैोौ])ं$", "", text.translate(_FOLD))


def spelling_penalty(form: str, word: str) -> int:
    """How far `word` is from the standard spelling `form` of the same fold."""
    if form == word:
        return 0
    # A nasal inside the word usually makes a different word: सोंड, सोड.
    return 10 if _without_length(form) == _without_length(word) else 22
