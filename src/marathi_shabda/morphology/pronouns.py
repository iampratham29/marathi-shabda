"""
Pronoun (सर्वनाम) recognition.

Pronouns are a closed class, but their forms are irregular (मी → मला, माझ्यावर),
so the general suffix rules cannot recover the base. Here the paradigms are
written out. A word is a pronoun only when the *whole* word is a known form, or
a known stem plus a known ending, optionally followed by an emphasis particle
(च, ही, तरी, ...). Words such as यातना or मजबूत are therefore never touched.

The base form (lemma) is the masculine singular nominative:
    तिच्या, त्यांना, तयाचा → तो      या, हिला, ह्यांचे → हा
    माझ्या, मज → मी                  आपुल्या, आपल्याला → आपण

Number, person and gender describe the pronoun itself, not the noun a
possessive agrees with: त्यांचा is plural because the owners are several.
"""

from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Tuple

from marathi_shabda.models import (
    GenderType,
    NumberType,
    PersonType,
    POSTag,
    VibhaktiType,
    WordReading,
)
from marathi_shabda.morphology.endings import (
    AGREEMENT as _AGREEMENT,
    DATIVE as _DATIVE,
    OBLIQUE as _OBLIQUE,
    Cases as _Cases,
    Ending as _Ending,
    build_endings as _build_endings,
    reported_cases as _reported_cases,
)

_V = VibhaktiType
_SG, _PL = NumberType.SINGULAR, NumberType.PLURAL
_M, _F, _N = GenderType.MASCULINE, GenderType.FEMININE, GenderType.NEUTER
_P1, _P2, _P3 = PersonType.FIRST, PersonType.SECOND, PersonType.THIRD


@dataclass(frozen=True)
class PronounForm:
    """What is known about one pronoun form."""
    lemma: str
    readings: Tuple[WordReading, ...] = ()
    # Other bases the same spelling can have; non-empty means ambiguous.
    alternatives: Tuple[str, ...] = ()
    # Possessive whose meaning fits better than the lemma's (माझ्या → माझा "my").
    gloss_form: Optional[str] = None


# ---------------------------------------------------------------------------
# Paradigms
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class _Pronoun:
    lemma: str
    number: Optional[NumberType] = None
    persons: Tuple[PersonType, ...] = ()
    genders: Tuple[GenderType, ...] = ()
    # Nominatives.
    direct: str = ""
    # Nominatives whose ending marks number and gender (तो, ती, ते, असा, अशी).
    marked: str = ""
    # Stems that take every case ending and postposition; also valid alone.
    oblique: str = ""
    # Stems that take endings but are not words by themselves (त्याज-वर).
    bound: str = ""
    # Possessive stems: माझ- gives माझा, माझी ..., and माझ्या- takes endings.
    possessive: str = ""
    # Agreeing stems that are not possessive: कोणत- gives कोणता, कोणती ...
    agreeing: str = ""
    # Irregular case forms, spelled out.
    dative: str = ""
    instrumental: str = ""
    locative: str = ""
    alternatives: Tuple[str, ...] = ()


_PRONOUNS: Tuple[_Pronoun, ...] = (
    # --- Personal ---------------------------------------------------------
    _Pronoun("मी", _SG, (_P1,), direct="मी मीं", bound="मज", possessive="माझ",
             dative="मला मज माते मातें", instrumental="म्या म्यां"),
    _Pronoun("तू", _SG, (_P2,), direct="तू तूं", bound="तुज तुझ", possessive="तुझ",
             dative="तुला तुज तूते तूतें", instrumental="त्वा त्वां तुवा"),
    _Pronoun("आम्ही", _PL, (_P1,), direct="आम्ही आम्हीं", oblique="आम्हा आम्हां",
             possessive="आमच आमुच अमुच"),
    _Pronoun("तुम्ही", _PL, (_P2,), direct="तुम्ही तुम्हीं", oblique="तुम्हा तुम्हां",
             possessive="तुमच तुमुच"),
    # आपण is inclusive "we", honorific "you" and reflexive "self": one base.
    _Pronoun("आपण", _PL, (_P1, _P2), direct="आपण", oblique="आपणा आपणां", bound="आपण",
             possessive="आपल आपुल अपुल आपापल आपआपल",
             locative="आपसात आपसांत आपापसात आपापसांत"),
    # --- Third person / demonstrative / relative --------------------------
    _Pronoun("तो", _SG, (_P3,), (_M, _N), marked="तो ती ते तें",
             oblique="त्या तया तये तयें", bound="त्याज", possessive="त्याच तयाच",
             instrumental="तेणे तेणें तेणेकरून तेणेंकरून"),
    _Pronoun("तो", _SG, (_P3,), (_F,), oblique="तिये", bound="तिज", possessive="तिच",
             dative="तिला तिस तिज", instrumental="तिने तिनें तिनं तिनी",
             locative="तीत"),
    _Pronoun("तो", _PL, (_P3,), (_M, _F, _N), oblique="त्यां तयां",
             possessive="त्यांच तयांच"),
    _Pronoun("हा", _SG, (_P3,), (_M, _N), marked="हा ही हे हें",
             oblique="या ह्या इया", bound="याज ह्याज", possessive="याच ह्याच",
             instrumental="येणेप्रमाणे"),
    _Pronoun("हा", _SG, (_P3,), (_F,), oblique="इये", possessive="हिच",
             dative="हिला", instrumental="हिने हिनें हिनं"),
    _Pronoun("हा", _PL, (_P3,), (_M, _F, _N), oblique="यां ह्यां",
             possessive="यांच ह्यांच"),
    _Pronoun("जो", _SG, (_P3,), (_M, _N), marked="जो जी जे जें",
             oblique="ज्या जये जयें", bound="ज्याज", possessive="ज्याच",
             instrumental="जेणे जेणें जेणेकरून जेणेंकरून"),
    _Pronoun("जो", _SG, (_P3,), (_F,), oblique="जिये", possessive="जिच",
             dative="जिला", instrumental="जिने जिनं"),
    _Pronoun("जो", _PL, (_P3,), (_M, _F, _N), oblique="ज्यां", bound="जयां",
             possessive="ज्यांच जयांच"),
    # --- Interrogative / indefinite ---------------------------------------
    _Pronoun("कोण", direct="कोण कुण कवण", oblique="कवणा", possessive="कवणाच",
             instrumental="कवणे कवणें"),
    # कोणा-/कुणा- is the oblique of both कोण "who" and कोणी "someone".
    _Pronoun("कोण", _SG, oblique="कोणा कोणे", possessive="कोणाच",
             alternatives=("कोणी",)),
    _Pronoun("कोण", _PL, oblique="कोणां", possessive="कोणांच", alternatives=("कोणी",)),
    _Pronoun("कोणी", _SG, oblique="कुणा", possessive="कुणाच", alternatives=("कोण",)),
    _Pronoun("कोणी", _PL, oblique="कुणां", possessive="कुणांच", alternatives=("कोण",)),
    _Pronoun("कोणी", direct="कोणी कोणीं कुणी कुणीं कोणीएक कुणीएक",
             oblique="कोण्या कुण्या"),
    _Pronoun("काय", direct="काय", oblique="कासया", bound="कशा कश्या",
             possessive="कशाच कायच", agreeing="कायस"),
    _Pronoun("काही", direct="काही कांही काहीबाही काहीएक", bound="काही कांही",
             possessive="काहीच", agreeing="काहीस"),
    _Pronoun("काही", _PL, oblique="काहीं कांहीं", possessive="काहींच"),
    _Pronoun("किती", direct="किती कितीक कितीदा", bound="किती", possessive="कितीच",
             agreeing="कितीस"),
    _Pronoun("किती", _PL, oblique="कितीं", possessive="कितींच"),
    _Pronoun("कित्येक", _PL, direct="कित्येक", oblique="कित्येका कित्येकां",
             possessive="कित्येकांच"),
    _Pronoun("कोणता", agreeing="कोणत कोणच"),
    _Pronoun("कुठला", agreeing="कुठल कोठल"),
    _Pronoun("कसला", agreeing="कसल"),
    # --- Reflexive / reciprocal -------------------------------------------
    _Pronoun("स्वतः", direct="स्वतः स्वत स्वता", bound="स्वतः स्वत स्वता",
             possessive="स्वतःच स्वतच स्वताच"),
    _Pronoun("निज", direct="निज", alternatives=("निजणे",)),
    _Pronoun("खुद्द", direct="खुद्द"),
    _Pronoun("एकमेक", _PL, direct="एकमेक", oblique="एकमेका एकमेकां एकमेकीं",
             possessive="एकमेकाच एकमेकांच एकमेकींच"),
    _Pronoun("परस्पर", _PL, direct="परस्पर", oblique="परस्परां", possessive="परस्परांच"),
    # --- Pronominal adjectives --------------------------------------------
    _Pronoun("असा", marked="असा अशी असे असं असें ऐसा ऐसी ऐशी ऐसे ऐसें",
             oblique="अशा अश्या ऐशा ऐशिया", possessive="अशाच"),
    _Pronoun("असा", _PL, oblique="अशां", possessive="अशांच"),
    _Pronoun("तसा", marked="तसा तशी तसे तसं तसें तैसा तैसी तैशी तैसे तैसें",
             oblique="तशा तश्या तैशा", possessive="तशाच"),
    _Pronoun("जसा", marked="जसा जशी जसे जसं जसें जैसा जैसी जैशी जैसे जैसें",
             oblique="जशा जश्या जैशा", possessive="जशाच"),
    # कशाला, कशाने ... are case forms of काय, so these
    # two stems take endings only under काय.
    _Pronoun("कसा", marked="कसा कशी कसे कसं कसें कैसा कैसी कैशी कैसे कैसें",
             oblique="कशा कश्या कैशा"),
    _Pronoun("इतका", agreeing="इतक इतुक"),
    _Pronoun("तितका", agreeing="तितक तितुक"),
    _Pronoun("जितका", agreeing="जितक जितुक"),
    _Pronoun("एवढा", agreeing="एवढ एव्हढ येवढ"),
    _Pronoun("तेवढा", agreeing="तेवढ तेव्हढ"),
    _Pronoun("जेवढा", agreeing="जेवढ जेव्हढ"),
    _Pronoun("केवढा", agreeing="केवढ केव्हढ"),
    _Pronoun("तसला", agreeing="तसल"),
    # Case forms of असला (असल्याने, असल्यास) belong to the verb असणे and are
    # deliberately left out.
    _Pronoun("असला", marked="असला असली असले असलं", direct="असल्या",
             alternatives=("असणे",)),
    # --- Quantifying pronouns ---------------------------------------------
    _Pronoun("सर्व", direct="सर्व", oblique="सर्वा", possessive="सर्वाच"),
    _Pronoun("सर्व", _PL, oblique="सर्वां", possessive="सर्वांच"),
    _Pronoun("सगळा", agreeing="सगळ"),
    _Pronoun("सारा", oblique="साऱ्या सार्या", agreeing="सार"),
    _Pronoun("सारा", _PL, oblique="साऱ्यां सार्यां"),
    _Pronoun("अवघा", agreeing="अवघ"),
    _Pronoun("इतर", direct="इतर", oblique="इतरा"),
    _Pronoun("इतर", _PL, oblique="इतरां", possessive="इतरांच"),
    _Pronoun("प्रत्येक", _SG, direct="प्रत्येक प्रत्येकी", oblique="प्रत्येका",
             bound="प्रत्येकी", possessive="प्रत्येकाच प्रत्येकीच"),
    _Pronoun("अमुक", direct="अमुक", oblique="अमुका", possessive="अमुकाच"),
    _Pronoun("तमुक", direct="तमुक", oblique="तमुका", possessive="तमुकाच"),
    _Pronoun("अमका", agreeing="अमक"),
    _Pronoun("तमका", agreeing="तमक"),
    _Pronoun("फलाणा", agreeing="फलाण"),
    # Old जया- "whom" is spelled like जय "victory". Only the forms common in old
    # verse are read as the pronoun; जयाने, जयावर etc. stay with जय.
    _Pronoun("जो", _SG, (_P3,), (_M, _N), oblique="जया", dative="जयास जयासी जयाला",
             possessive="जयाच", alternatives=("जय",)),
)

# One spelling, two words: the other word is added to the alternatives.
_HOMOGRAPHS: Dict[str, str] = {
    "या": "येणे",       # these / come!
    "असे": "असणे",      # such / was
    "मजला": "मजला",    # to me / storey
    "जिने": "जिना",     # by whom / stairs
    "कशा": "काय",       # how / what (oblique)
    "कश्या": "काय",
    "ह्यात": "ह्यात",     # in this / lifetime
    "सर्वा": "सर्वा",     # all / gleanings
}
# Real words that only look like a pronoun form.
_NOT_PRONOUNS = frozenset(("अशांत", "हातरी", "तीस", "हां", "जीने"))

_NOMINATIVES = {
    "तो": {_M: "तो", _F: "ती", _N: "ते"},
    "हा": {_M: "हा", _F: "ही", _N: "हे"},
    "जो": {_M: "जो", _F: "जी", _N: "जे"},
}

_PARTICLES = ("देखील", "सुद्धा", "तरी", "तरि", "ही", "हीं", "हि", "चि", "च")
# Old emphatic ची (तोची, मीची) only after these; elsewhere ची is the genitive.
_OLD_CHI_HOSTS = frozenset("मी तू तो ती ते हा ही हे जो जे अवघा असा ऐसा ऐसे".split())
_INDEFINITE_PARTICLES = frozenset(("ही", "हीं", "हि", "तरी", "तरि"))


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

def _reading(p: _Pronoun, **features) -> WordReading:
    genders = tuple(features.pop("genders", p.genders))
    names = _NOMINATIVES.get(p.lemma)
    values = {
        "lemma": p.lemma,
        "pos": POSTag.PRONOUN,
        "number": p.number,
        "persons": list(p.persons),
        "genders": list(genders),
        "base_forms": [names[g] for g in genders] if names and genders else [p.lemma],
    }
    values.update(features)
    return WordReading(**values)


def _case_readings(p: _Pronoun, cases: _Cases) -> List[WordReading]:
    return [_reading(p, vibhakti=c) for c in cases]


def _agreement_readings(p: _Pronoun, ending: str) -> List[WordReading]:
    return [
        _reading(p, vibhakti=_V.PRATHAMA, number=number, genders=(gender,))
        for number, gender in _AGREEMENT[ending]
    ]


def _oblique_readings(p: _Pronoun, word: str) -> List[WordReading]:
    """Bare सामान्यरूप (त्या मुलाला); for त्या, या, ज्या, इतक्या also a nominative."""
    readings = []
    demonstrative = word in ("त्या", "या", "ह्या", "ज्या")
    if demonstrative or not p.persons and word.endswith(("्या", "शा")):
        readings.append(_reading(p, vibhakti=_V.PRATHAMA, number=_PL, genders=(_F,)))
    if demonstrative:
        # As a determiner it goes with any noun: त्या मुलाला, त्या मुलींना.
        readings.append(_reading(p, is_oblique=True, number=None, genders=(_M, _F, _N)))
    else:
        readings.append(_reading(p, is_oblique=True))
    return readings


def _marked_ending(word: str) -> str:
    return max((e for e in _AGREEMENT if word.endswith(e)), key=len)


def _fold(word: str) -> str:
    """Ignore what old and informal spelling vary: इ/उ length, final anusvara.

    The anusvara stays after a bare consonant (कसं) and inside a word, where it
    marks the plural (त्यांचा).
    """
    if len(word) > 2 and word.endswith("ं") and not "क" <= word[-2] <= "ह":
        word = word[:-1]
    return word.replace("ी", "ि").replace("ू", "ु")


class _Tables:
    """Whole forms, and stems and endings that combine freely."""

    def __init__(self) -> None:
        self.words: Dict[str, PronounForm] = {}
        self.stems: Dict[str, _Pronoun] = {}
        self.endings = _build_endings()
        for p in _PRONOUNS:
            self._add_pronoun(p)
        for word, other in _HOMOGRAPHS.items():
            form = self.find(word)
            assert form is not None, word
            self.words[word] = replace(form, alternatives=form.alternatives + (other,))

    def folded(self) -> "_Tables":
        other = _Tables.__new__(_Tables)
        for name in ("words", "stems", "endings"):
            table: Dict = {}
            for key, value in getattr(self, name).items():
                table.setdefault(_fold(key), value)
            setattr(other, name, table)
        return other

    def _add_pronoun(self, p: _Pronoun) -> None:
        def add(word: str, readings: List[WordReading], gloss: Optional[str] = None) -> None:
            self.words.setdefault(
                word, PronounForm(p.lemma, tuple(readings), p.alternatives, gloss)
            )

        for word in p.direct.split():
            add(word, [_reading(p, vibhakti=_V.PRATHAMA)])
        for word in p.marked.split():
            add(word, _agreement_readings(p, _marked_ending(word)))
        for word in p.dative.split():
            add(word, _case_readings(p, _DATIVE))
        for word in p.instrumental.split():
            add(word, _case_readings(p, (_V.TRUTIYA,)))
        for word in p.locative.split():
            add(word, _case_readings(p, (_V.SAPTAMI,)))
        for word in p.oblique.split():
            add(word, _oblique_readings(p, word))
            self.stems.setdefault(word, p)
        for stem in p.bound.split():
            self.stems.setdefault(stem, p)
        for stem in p.possessive.split():
            for e in tuple(_AGREEMENT) + _OBLIQUE:
                add(stem + e, _case_readings(p, (_V.SHASHTHI,)), stem + "ा")
            # त्यांच्या-साठी, and the formal त्यांचे-साठी
            for e in _OBLIQUE + ("े",):
                self.stems.setdefault(stem + e, p)
        for stem in p.agreeing.split():
            for e in _AGREEMENT:
                add(stem + e, _agreement_readings(p, e))
            for e in _OBLIQUE:
                plural = replace(p, number=_PL) if e.endswith("ं") else p
                add(stem + e, _oblique_readings(plural, stem + e))
                self.stems.setdefault(stem + e, plural)

    def find(self, word: str) -> Optional[PronounForm]:
        if word in self.words:
            return self.words[word]
        for i in range(1, len(word)):
            p = self.stems.get(word[:i])
            ending = self.endings.get(word[i:])
            if p is not None and ending is not None:
                return _combine(p, word[:i], word[i:], ending)
        return None


def _combine(p: _Pronoun, stem: str, suffix: str, ending: _Ending) -> PronounForm:
    if suffix in ("ना", "नां"):  # त्याना is written for त्यांना
        p = replace(p, number=_PL if p.number or p.genders else None)
        if p.genders == (_M, _N):
            p = replace(p, genders=(_M, _F, _N))
    readings = [
        _reading(p, vibhakti=c, postposition=ending.postposition)
        for c in _reported_cases(ending)
    ]
    return PronounForm(p.lemma, tuple(readings), p.alternatives)


# ---------------------------------------------------------------------------
# Lookup
# ---------------------------------------------------------------------------

_exact: Optional[_Tables] = None
_variant: Optional[_Tables] = None


def _clean(word: str) -> str:
    """Drop verse punctuation (। ॥) and sung lengthening; fix स्वत: → स्वतः."""
    word = word.replace("स्वत:", "स्वतः")
    return word.strip(" ।॥|.,;:!?…'\"‘’“”()[]-–—Sऽ")


def _find(word: str, tables: _Tables, fold: bool) -> Optional[PronounForm]:
    """Look up the word, then the word without its emphasis particles."""
    particles: List[str] = []
    while word and word not in _NOT_PRONOUNS:
        form = tables.find(_fold(word) if fold else word)
        if form is not None:
            return _apply_particles(form, particles)
        if word.endswith("ची") and word[:-2] in _OLD_CHI_HOSTS:
            word = word[:-2]
            continue
        particle = next((p for p in _PARTICLES if word.endswith(p)), None)
        if particle is None:
            return None
        particles.append(particle)
        word = word[:-len(particle)]
    return None


def _apply_particles(form: PronounForm, particles: List[str]) -> PronounForm:
    if not particles:
        return form
    # कोणाचाही, कुणालातरी, कोणही can only be the indefinite कोणी.
    if _INDEFINITE_PARTICLES.intersection(particles) and form.lemma in ("कोण", "कोणी"):
        readings = tuple(
            replace(r, lemma="कोणी", base_forms=["कोणी"]) for r in form.readings
        )
        return replace(form, lemma="कोणी", readings=readings, alternatives=())
    # याच, असेच: with emphasis the verb reading (come!, was) drops out.
    if form.alternatives in (("येणे",), ("असणे",)) and form.lemma in ("हा", "असा"):
        return replace(form, alternatives=())
    return form


def find_pronoun(word: str) -> Optional[PronounForm]:
    """Return the analysis if `word` is a pronoun form in its exact spelling."""
    global _exact
    if _exact is None:
        _exact = _Tables()
    return _find(_clean(word), _exact, fold=False)


def find_pronoun_variant(word: str) -> Optional[PronounForm]:
    """Like find_pronoun, but accepts old or informal spelling (कुणि, हि, तूला).

    Callers must try the dictionary first: a real word beats a respelling.
    """
    global _variant
    if _variant is None:
        _variant = _Tables().folded()
    return _find(_clean(word), _variant, fold=True)
