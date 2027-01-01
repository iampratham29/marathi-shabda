"""
Noun and adjective forms, built forwards from a base word.

`noun_paradigms` gives the stems a base word takes in each gender
(घोडा → घोड्या-, घोडे, घोड्यां-), and `match_noun` tells whether a given word
is one of the forms those stems produce.
"""

from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, FrozenSet, Iterator, List, Optional, Tuple

from marathi_shabda.models import (
    GenderType,
    NumberType,
    POSTag,
    VibhaktiType,
    WordReading,
)
from marathi_shabda.morphology.endings import (
    AGREEMENT,
    OBLIQUE,
    Ending,
    build_endings,
    reported_cases,
)
from marathi_shabda.morphology.spelling import fold, spelling_penalty

_V = VibhaktiType
_SG, _PL = NumberType.SINGULAR, NumberType.PLURAL
_M, _F, _N = GenderType.MASCULINE, GenderType.FEMININE, GenderType.NEUTER

_VOWEL_SIGNS = "ािीुूृेैोौंः्"
_LETTER_TO_SIGN = {"ई": "ी", "ऊ": "ू", "इ": "ि", "उ": "ु"}


@dataclass(frozen=True)
class Paradigm:
    """Stems of one base word in one gender."""
    gender: GenderType
    oblique_sg: Tuple[str, ...]
    direct_pl: Tuple[str, ...]
    oblique_pl: Tuple[str, ...]  # without the final anusvara
    regular: bool = True  # False for the rarer pattern of its ending
    rank: int = 0         # adjustment while the gender is not known


@dataclass(frozen=True)
class Match:
    """One way to build the word, with how convincing it is (0-100)."""
    reading: WordReading
    score: int


# Stems that no rule gives.
_IRREGULAR: Dict[str, Tuple[Paradigm, ...]] = {
    "ऊन": (Paradigm(_N, ("उन्हा",), ("उन्हे", "उन्हं"), ("उन्हा",)),),
    "मुलगा": (Paradigm(_M, ("मुला", "मुलग्या"), ("मुलगे", "मुले"), ("मुला", "मुलग्या")),),
    "मुलगी": (Paradigm(_F, ("मुली",), ("मुली",), ("मुली",)),),
    "बायको": (Paradigm(_F, ("बायको", "बायके"), ("बायका",), ("बायका",)),),
    "भाऊ": (Paradigm(_M, ("भावा", "भाऊ"), ("भाऊ",), ("भावा",)),),
    "जाऊ": (Paradigm(_F, ("जावे", "जाऊ"), ("जावा",), ("जावा",)),),
    "बाई": (Paradigm(_F, ("बाई",), ("बाया", "बायका"), ("बाया", "बायका")),),
}


# Folded irregular stem → its bases: मुला → मुलगा, उन्हा → ऊन.
IRREGULAR_BASES: Dict[str, List[str]] = {}
for _base, _paradigms in _IRREGULAR.items():
    for _p in _paradigms:
        for _stem in set(_p.oblique_sg + _p.direct_pl + _p.oblique_pl):
            IRREGULAR_BASES.setdefault(fold(_stem), []).append(_base)


def _stem_variants(base: str) -> List[str]:
    """The stem before an ending: फूल → फुल, माणूस → माणस, पाऊल → पावल."""
    variants = [base]
    for i in (len(base) - 2, len(base) - 3):
        # The last vowel sits before one final consonant (or consonant + sign).
        if i < 1 or base[i] not in "ीूऊईिु":
            continue
        if i == len(base) - 3 and base[-1] not in "़":
            continue
        head, vowel, tail = base[:i], base[i], base[i + 1:]
        short = {"ी": "ि", "ू": "ु", "ऊ": "उ", "ई": "इ"}.get(vowel)
        if short:
            variants.append(head + short + tail)
        # माणूस → माणस, काळीज → काळज, but not अधीर → अधर.
        syllables = len([c for c in head if "क" <= c <= "ह" or "अ" <= c <= "औ"])
        before = head[-2:-1]
        if vowel in "ूु" and syllables >= 2 or vowel in "ीि" and before in ("ा", "े", "ो"):
            variants.append(head + tail)
        if vowel in "ऊउ" and head[-1] in "ाे":  # पाऊस → पावस, देऊळ → देवळ
            variants.append(head + "व" + tail)
        if vowel == "ई":
            variants.append(head + "य" + tail)
    return variants


@lru_cache(maxsize=4096)
def noun_paradigms(base: str) -> Tuple[Paradigm, ...]:
    """Every paradigm the ending of `base` allows, one or more per gender."""
    if base in _IRREGULAR:
        return _IRREGULAR[base]
    if len(base) < 2:
        return ()
    last, head = base[-1], base[:-1]

    if last == "ा":
        oblique = [head + "्या"]
        if head.endswith("य"):
            oblique = [base]
        if head.endswith("स"):  # पैसा → पैशा
            oblique += [head[:-1] + "शा", head[:-1] + "श्या"]
        return (
            Paradigm(_M, tuple(oblique), (head + "े",), tuple(oblique)),
            Paradigm(_F, (head + "े",), (base,), (base,), rank=-2),
            # राजा, आत्मा, दादा keep their ending.
            Paradigm(_M, (base,), (base, head + "े"), (base,), regular=False),
        )
    if last == "ी":
        ya = head + "्या"
        if head.endswith("श") or head.endswith("स"):
            ya_all: Tuple[str, ...] = (ya, head + "ा")
        else:
            ya_all = (ya,)
        return (
            Paradigm(_F, (base,), ya_all, ya_all),
            Paradigm(_F, (base,), (base,), (base,), regular=False),
            Paradigm(_N, (ya,), (base,), (ya,), rank=-6),
            Paradigm(_M, (base,), (base,), (base,)),
            Paradigm(_M, (ya,), (base,), (ya,), regular=False),
        )
    if last == "ई":
        return (
            Paradigm(_F, (base,), (head + "या", base), (head + "या", base)),
            Paradigm(_M, (base,), (base,), (base,)),
        )
    if last in "ूऊ":
        va = head + ("वा" if last == "ऊ" else "ा")
        return (
            Paradigm(_N, (va,), (va[:-1] + "े", va[:-1] + "ं"), (va,), rank=-12),
            Paradigm(_M, (base,), (base,), (base,)),
            Paradigm(_M, (head + "वा",), (base,), (head + "वा",), regular=False),
            Paradigm(_F, (base, head + "वे"), (base, head + "वा"), (base, head + "वा"),
                     regular=False),
        )
    if last == "े":
        ya = head + "्या"
        return (Paradigm(_N, (ya,), (head + "ी",), (ya,)),)
    if last in "िुो":
        return (Paradigm(_M, (base,), (base,), (base,)),)
    if last in _VOWEL_SIGNS:
        return ()

    # Consonant endings.
    stems = _stem_variants(base)
    soft = [s[:-1] + "श" for s in stems if s.endswith("स")]  # तुळस → तुळशी

    def add(sign: str, source: List[str] = stems) -> Tuple[str, ...]:
        return tuple(s + sign for s in source)

    return (
        Paradigm(_N, add("ा"), add("े") + add("ं"), add("ा")),
        Paradigm(_M, add("ा"), (base, base + "ं"), add("ा")),
        Paradigm(_F, add("े"), add("ा"), add("ा")),
        Paradigm(_F, add("ी", stems + soft), add("ी", stems + soft), add("ी", stems + soft)),
    )


@lru_cache(maxsize=1)
def _noun_endings() -> Dict[str, Ending]:
    """All endings after an oblique stem, including चा and च्या + postposition."""
    plain = build_endings()
    endings = dict(plain)
    for e in tuple(AGREEMENT) + OBLIQUE:
        endings["च" + e] = Ending((_V.SHASHTHI,))
    for suffix, ending in plain.items():
        endings.setdefault("च्या" + suffix, ending)
    return endings


@lru_cache(maxsize=1)
def _folded_endings() -> Dict[str, Ending]:
    endings: Dict[str, Ending] = {}
    for suffix, ending in _noun_endings().items():
        endings.setdefault(fold(suffix), ending)
    return endings


def match_noun(
    word: str,
    base: str,
    pos: Optional[POSTag] = None,
    genders: FrozenSet[GenderType] = frozenset(),
) -> Iterator[Match]:
    """Yield every reading of `word` as a form of the noun `base`."""
    folded = fold(word)
    if not genders and len([c for c in base if "अ" <= c <= "ह"]) < 2:
        return  # one-letter bases (गू, पू) match far too much
    for paradigm in noun_paradigms(base):
        if genders and paradigm.gender not in genders:
            continue
        for reading, score, form in _paradigm_forms(word, folded, base, paradigm, bool(genders)):
            if not paradigm.regular:
                score -= 5
            score += 3 if genders else paradigm.rank
            score -= spelling_penalty(form, word)
            reading.pos = pos or POSTag.NOUN
            yield Match(reading, score)


def _paradigm_forms(
    word: str, folded: str, base: str, p: Paradigm, genders_known: bool
) -> Iterator[Tuple[WordReading, int, str]]:
    def reading(number: NumberType, vibhakti: Optional[VibhaktiType], **extra) -> WordReading:
        return WordReading(
            lemma=base, vibhakti=vibhakti, number=number, genders=[p.gender],
            base_forms=[base], **extra,
        )

    # Case endings and postpositions on the oblique stem.
    for number, stems, mark in ((_SG, p.oblique_sg, ""), (_PL, p.oblique_pl, "ं")):
        for stem in stems:
            stem += mark
            if word.startswith(stem) and word[len(stem):] in _noun_endings():
                suffix, ending = word[len(stem):], _noun_endings()[word[len(stem):]]
            elif folded.startswith(fold(stem)) and folded[len(fold(stem)):] in _folded_endings():
                suffix, ending = "", _folded_endings()[folded[len(fold(stem)):]]
            else:
                continue
            for vibhakti in reported_cases(ending):
                yield (
                    reading(number, vibhakti, postposition=ending.postposition),
                    80, stem + suffix,
                )

    for form in p.direct_pl:
        if form != base and fold(form) == folded:
            # घोडे and भिंती look like other forms more often than फुले does.
            weak = base.endswith("ा") or p.gender == _F
            yield reading(_PL, _V.PRATHAMA), 64 if weak else 70, form

    # Bare oblique: vocative (देवा, राधे) or a poetic case form (घरा, वना).
    for form in p.oblique_sg:
        if form != base and fold(form) == folded:
            score = 45 if p.gender == _F else 57
            # देवा, राधे: only the vocative and poetic forms stand alone.
            yield reading(_SG, _V.SAMBODHANA, is_oblique=True), score, form
    for form in p.oblique_pl:
        if fold(form + "ं") == folded and word.endswith("ं"):
            yield reading(_PL, None, is_oblique=True), 57, form + "ं"
        if word.endswith("नो") and fold(form + "नो") == folded:
            yield reading(_PL, _V.SAMBODHANA), 80, form + "नो"

    # घरी, मनी (सप्तमी ई) and सुखे, भावें (old तृतीया ए).
    if p.gender != _F and base[-1] not in _VOWEL_SIGNS and base[-1] not in _LETTER_TO_SIGN:
        for stem in _stem_variants(base):
            if folded == fold(stem + "ी"):
                form = word if word[:-1] == stem + "ी" else stem + "ी"
                yield reading(_SG, _V.SAPTAMI), 60, form
            if folded == fold(stem + "े"):
                form = word if word[:-1] == stem + "े" else stem + "े"
                yield reading(_SG, _V.TRUTIYA), 55 if genders_known else 45, form


def match_adjective(
    word: str, base: str, pos: Optional[POSTag] = None
) -> Iterator[Match]:
    """Agreeing forms of an आ-adjective: निळा → निळी, निळे, निळं, निळ्या."""
    if pos == POSTag.NOUN or not base.endswith("ा") or len(base) < 3:
        return
    stem, folded = base[:-1], fold(word)
    known = 4 if pos == POSTag.ADJECTIVE else -5

    def reading(number, genders, vibhakti=None, oblique=False) -> WordReading:
        return WordReading(
            lemma=base, pos=pos or POSTag.ADJECTIVE, vibhakti=vibhakti, number=number,
            genders=genders, base_forms=[base], is_oblique=oblique,
        )

    for ending, marks in AGREEMENT.items():
        form = stem + ending
        if form != base and ending != "ो" and fold(form) == folded:
            score = 71 + known - spelling_penalty(form, word)
            for number, gender in marks:
                yield Match(reading(number, [gender], _V.PRATHAMA), score)
            break
    if fold(stem + "्या") == folded:
        score = 72 + known - spelling_penalty(stem + "्या", word)
        yield Match(reading(_PL, [_F], _V.PRATHAMA), score)
        yield Match(reading(None, [], oblique=True), score)
