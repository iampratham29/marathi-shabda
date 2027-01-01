"""
Lemma extraction engine.

Philosophy: Rules generate candidates. Dictionary validates truth.
"""

from dataclasses import replace
from typing import List, Optional

from marathi_shabda.dictionary import DictionaryAdapter
from marathi_shabda.dictionary.headwords import Headword
from marathi_shabda.models import LemmaResult, POSTag
from marathi_shabda.morphology.analyzer import agreeing_base, analyze, is_irregular_verb_form, lemmas
from marathi_shabda.morphology.nouns import Match
from marathi_shabda.morphology.pronouns import (
    PronounForm,
    find_pronoun,
    find_pronoun_variant,
)
from marathi_shabda.normalization import safe_normalize

# Verse and sentence marks that stay attached to words (मजला।, आलें।).
_PUNCTUATION = " ।॥|.,;:!?…'\"‘’“”()[]-–—ऽ"

# Up to this score a reading rests on a form that many other words also have
# (a bare root, घरी, देवा), not on a clear ending.
_WEAK_SCORE = 64


def _pronoun_result(word: str, normalized: str, form: PronounForm) -> LemmaResult:
    """Build the result for a recognised pronoun form."""
    ambiguous = bool(form.alternatives)
    readings = list(form.readings)
    for other in form.alternatives:
        if other in ("कोण", "कोणी"):  # कोणाला has the same cases under both
            readings += [replace(r, lemma=other, base_forms=[other]) for r in form.readings]
    first = form.readings[0]
    numbers = {r.number for r in form.readings}
    number = numbers.pop() if len(numbers) == 1 else None

    parts = [f"Pronoun form of {form.lemma}"]
    cases = [r.vibhakti.value for r in form.readings if r.vibhakti]
    if cases:
        parts.append("/".join(dict.fromkeys(cases)))
    if number:
        parts.append(number.value)
    if first.postposition:
        parts.append(f"postposition {first.postposition}")
    if ambiguous:
        parts.append(f"could also be {', '.join(form.alternatives)}")

    if ambiguous:
        confidence = 0.7
    else:
        confidence = 1.0 if normalized == form.lemma else 0.9

    return LemmaResult(
        original=word,
        lemma=form.lemma,
        confidence=confidence,
        detected_vibhakti=first.vibhakti,
        ambiguous=ambiguous,
        candidates=[form.lemma, *form.alternatives],
        explanation=", ".join(parts),
        pos=POSTag.PRONOUN,
        number=number,
        postposition=first.postposition,
        readings=readings,
        gloss_form=form.gloss_form,
    )


def _headword_result(
    word: str, normalized: str, entry: Headword, matches: List[Match]
) -> LemmaResult:
    """Build the result for a word that is itself a dictionary entry.

    How else it could be formed (घरी: घर, सप्तमी) is added to `readings`.
    """
    reading = entry.reading()
    others = [m.reading for m in matches if m.score >= 57 and m.reading.lemma != normalized]
    return LemmaResult(
        original=word,
        lemma=normalized,
        confidence=1.0,
        detected_vibhakti=None,
        ambiguous=False,
        candidates=[normalized],
        explanation="Exact dictionary match",
        pos=reading.pos,
        readings=[reading, *others],
    )


def _analysis_result(
    word: str, matches: List[Match], unlisted: Optional[str] = None
) -> LemmaResult:
    """Build the result from verified readings, best first.

    `unlisted` is the word itself when the dictionary lacks it. If the readings
    are weak it may be a base word of its own, so it becomes the last candidate.
    """
    ranked = lemmas(matches)
    best = ranked[0][0]
    candidates = [lemma for lemma, _ in ranked]
    readings = []
    for lemma in candidates:
        top = max(m.score for m in matches if m.reading.lemma == lemma)
        for m in matches:
            if m.reading.lemma == lemma and m.score >= top - 12 and m.reading not in readings:
                readings.append(m.reading)
    if unlisted and matches[0].score <= _WEAK_SCORE and unlisted not in candidates:
        candidates.append(unlisted)
    ambiguous = len(candidates) > 1
    own = [r for r in readings if r.lemma == best]
    first = own[0]
    numbers = {r.number for r in own}
    number = numbers.pop() if len(numbers) == 1 else None

    parts = [f"{first.pos.value if first.pos else 'form'} {best}"]
    if first.vibhakti:
        cases = [r.vibhakti.value for r in own if r.vibhakti]
        parts.append("/".join(dict.fromkeys(cases)))
    if number:
        parts.append(number.value)
    if first.postposition:
        parts.append(f"postposition {first.postposition}")
    if ambiguous:
        parts.append(f"ambiguous: could also be {', '.join(candidates[1:])}")

    return LemmaResult(
        original=word,
        lemma=best,
        confidence=0.7 if ambiguous else 0.9,
        detected_vibhakti=first.vibhakti,
        ambiguous=ambiguous,
        candidates=candidates,
        explanation=", ".join(parts),
        pos=first.pos,
        number=number,
        postposition=first.postposition,
        readings=readings,
    )


def extract_lemma(
    word: str,
    dict_adapter: DictionaryAdapter
) -> LemmaResult:
    """
    Extract the lemma of a Marathi word.
    
    Order:
        1. Pronoun form (closed list). This comes before the dictionary, which
           lists forms like त्यांचे as headwords.
        2. Dictionary headword → returned as it is (confidence 1.0).
        3. Pronoun in old or informal spelling (कुणि, हि).
        4. Three-step analysis (see analyzer.py): strip the ending, change only
           the last letters, rebuild the form and keep what matches. Every
           reading that fits is returned in `readings`; the best lemma first.
        5. Nothing fits → the word itself (confidence 0.0).
    
    Args:
        word: Marathi word (Devanagari)
        dict_adapter: Dictionary adapter instance
    
    Returns:
        LemmaResult with lemma, confidence, and metadata
    """
    normalized = safe_normalize(word)
    
    if not normalized:
        return LemmaResult(
            original=word,
            lemma=word,
            confidence=0.0,
            explanation="Empty input after normalization"
        )
    
    pronoun = find_pronoun(normalized)
    if pronoun is not None:
        return _pronoun_result(word, normalized, pronoun)
    
    headwords = dict_adapter.headwords()
    cleaned = normalized.strip(_PUNCTUATION) or normalized
    for entry in headwords.by_word(cleaned):
        # आले is far more often "came" than "ginger".
        if not (
            entry.is_form
            or agreeing_base(entry, headwords)
            or is_irregular_verb_form(cleaned)
        ):
            return _headword_result(
                word, cleaned, entry, analyze(cleaned, dict_adapter)
            )
    
    pronoun = find_pronoun_variant(normalized)
    if pronoun is not None:
        return _pronoun_result(word, normalized, pronoun)
    
    matches = analyze(cleaned, dict_adapter)
    if matches:
        listed = bool(headwords.by_word(cleaned))
        return _analysis_result(word, matches, None if listed else cleaned)
    
    for entry in headwords.by_word(cleaned):
        return _headword_result(word, cleaned, entry, [])
    
    # No match found
    return LemmaResult(
        original=word,
        lemma=normalized,
        confidence=0.0,
        detected_vibhakti=None,
        ambiguous=False,
        candidates=[normalized],
        explanation="No form of a dictionary word matches"
    )
