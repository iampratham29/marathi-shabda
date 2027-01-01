"""
Three-step analysis of nouns, adjectives and verbs.

1. Strip only an ending from the word.
2. Change letters only at the end of what is left, to get possible base words,
   and keep those the dictionary knows.
3. Build the forms of each base word again. Keep it only if one of them is the
   word we started from.

So भावनांचा cannot give भवन: भवन + षष्ठी अनेकवचन is भवनांचा. It gives भावना.
"""

import re
from dataclasses import replace
from typing import Dict, List, Set, Tuple

from marathi_shabda.dictionary import DictionaryAdapter
from marathi_shabda.dictionary.headwords import Headword, Headwords
from marathi_shabda.models import POSTag, VibhaktiType
from marathi_shabda.morphology.nouns import IRREGULAR_BASES, Match, match_adjective, match_noun
from marathi_shabda.morphology.spelling import fold, spelling_penalty
from marathi_shabda.morphology.verbs import _PAST, _PURPOSE, _FIXED, match_verb

# The longest ending is about this long (च्या + postposition, करण्या + ...).
_MAX_ENDING = 16

# Verbs whose forms do not start with their root: गेला → जाणे.
_SUPPLETIVE: Dict[str, str] = {}
for _root, _stems in _PAST.items():
    for _stem in _stems.split():
        _SUPPLETIVE.setdefault(fold(_stem), _root + "णे")
for _root, _purpose in _PURPOSE.items():
    for _stem in _purpose:
        _SUPPLETIVE.setdefault(fold(_stem), _root + "णे")
_FIXED_FORMS: Dict[str, Set[str]] = {}
for _verb, _forms in _FIXED.items():
    for _form in _forms.split():
        _FIXED_FORMS.setdefault(fold(_form), set()).add(_verb)

_PARTICLES = ("देखील", "सुद्धा", "तरी", "ही", "हि", "चि", "च")
# Dialect and old spellings that no general rule covers.
_VARIANTS = {"गं": "ग", "गे": "ग", "अता": "आता", "जवा": "जेव्हा", "अभाळ": "आभाळ", "पासी": "पाशी"}
# Adverbs of place: तिथून, कुठवर, इथला from तिथे, कुठे, इथे.
_PLACE = {s: s + "े" for s in ("इथ", "तिथ", "जिथ", "येथ", "तेथ", "जेथ", "कुठ", "कोठ")}
_PLACE_ENDINGS = re.compile(r"(ून|ुन|ूनि|ुनि|ूनी|ुनी|ोनि|ोनी|ल[ाीें]|ल्या|वर|ं|पर्यंत|पासून)$")
# Endings that time words and adverbs take without a सामान्यरूप: आजचा, कालपासून.
_DIRECT_ENDINGS = re.compile(r"(च[ाीें]|च्या|पासून|पर्यंत|पुरत[ाीें])$")
_ISH = ("सा", "सी", "शी", "से", "सं", "सें", "शा", "श्या")  # -सा "-ish": छोटासा, जराशी


_IRREGULAR_PAST = frozenset(
    stem + ending
    for root in ("कर", "जा", "ये", "हो", "दे", "घे", "ने", "मर")
    for stem in _PAST[root].split()
    for ending in ("ा", "ी", "े", "ो", "ं", "ें", "्या")
)


def is_irregular_verb_form(word: str) -> bool:
    """Everyday past forms (आले, गेली, केला) that outrank a noun spelled alike."""
    return word in _IRREGULAR_PAST


def _base_keys(stem: str) -> List[str]:
    """Step 2: folded base words that can lose or change their end to give `stem`."""
    keys = [stem, stem + "णे"]
    keys += [stem + sign for sign in ("ा", "ि", "े", "ु", "िणे", "वणे")]
    last, head = stem[-1], stem[:-1]
    if last in "ािेुो" and len(head) > 1:
        keys.append(head + "ि")
    if last == "श" and head:  # पैशा- → पैसा, तुळशी → तुळस
        keys += [head + "सा", head + "स", head + "सि"]
    if last == "य" and head:  # आया → आई
        keys.append(head + "इ")
    if last == "व" and head:  # भावा → भाऊ
        keys += [head + "उ", head + "ु"]
    if len(stem) >= 3 and "क" <= last <= "ह":
        # Dropped or changed vowel before the last consonant: माणसा → माणूस,
        # काळजा → काळीज, पावला → पाऊल.
        keys += [head + sign + last for sign in ("ु", "ि")]
        if head[-1] == "व":
            keys += [head[:-1] + "उ" + last]
        if head[-1] == "य":
            keys += [head[:-1] + "इ" + last]
        if last == "श":
            keys += [head + sign + "स" for sign in ("ु", "ि")]
    return keys


def _candidates(word: str, headwords: Headwords) -> List[Headword]:
    """Steps 1 and 2: dictionary words that share the start of `word`."""
    folded = fold(word)
    keys: Dict[str, None] = {}
    for cut in range(len(folded), max(0, len(folded) - _MAX_ENDING - 1), -1):
        stem = folded[:cut]
        for key in _base_keys(stem):
            keys[key] = None
        for base in IRREGULAR_BASES.get(stem, ()):
            keys[fold(base)] = None
        if stem in _SUPPLETIVE:
            keys[fold(_SUPPLETIVE[stem])] = None
    if folded.startswith("बैस"):
        keys["बसणे"] = None
    for verb in _FIXED_FORMS.get(folded, ()):
        keys[fold(verb)] = None
    found: Dict[str, Headword] = {}
    for key in keys:
        for headword in headwords.by_fold(key):
            found[headword.word] = headword
    return list(found.values())


def _match_all(word: str, headwords: Headwords) -> List[Match]:
    """Step 3: keep candidates whose own forms include `word`."""
    matches: List[Match] = []
    folded = fold(word)
    for base in _candidates(word, headwords):
        if base.is_form or agreeing_base(base, headwords):
            continue
        bonus = 8 if base.verified else 0
        found: List[Match] = []
        if base.word == word and is_irregular_verb_form(word):
            found.append(Match(base.reading(), 70))
        if base.word.endswith(("णे", "णें")) and base.may_be(POSTag.VERB) and len(base.word) > 2:
            found += match_verb(word, base.word)
        if base.may_be(POSTag.NOUN) or base.may_be(POSTag.ADJECTIVE):
            noun_pos = None if base.may_be(POSTag.NOUN) else POSTag.ADJECTIVE
            found += match_noun(word, base.word, noun_pos, base.genders)
        if base.may_be(POSTag.ADJECTIVE):
            known = POSTag.ADJECTIVE if base.is_known(POSTag.ADJECTIVE) else None
            found += match_adjective(word, base.word, known)
        if base.word != word and fold(base.word) == folded:
            # The same word in another spelling: अजुन → अजून.
            found.append(Match(base.reading(), 74 - spelling_penalty(base.word, word)))
        if not base.genders and base.word + "णे" in headwords and word == base.word + "े":
            # नाचे, माने: with such a verb around, rather नाचणे than "dances".
            found = [Match(m.reading, m.score - 10) for m in found]
        matches += [Match(m.reading, m.score + bonus) for m in found]
    return matches


def agreeing_base(entry: Headword, headwords: Headwords) -> str:
    """थोडा for the entry थोडे: some entries are forms of an आ-adjective."""
    base = entry.word[:-1] + "ा"
    if entry.word.endswith("े") and entry.is_adjective and base in headwords:
        return base
    return ""


def _particular(word: str, headwords: Headwords) -> List[Match]:
    """Adverbs, which take a few endings directly, and listed variants."""
    matches: List[Match] = []
    variant = _VARIANTS.get(word)
    for stem in ("अता", "अभाळ"):
        if variant is None and word.startswith(stem):
            inner = _VARIANTS[stem] + word[len(stem):]
            return _match_all(inner, headwords) + _particular(inner, headwords)
    if variant:
        matches += [Match(b.reading(), 90) for b in headwords.by_word(variant)]
    place = _PLACE_ENDINGS.search(word)
    if place and word[:place.start()] in _PLACE:
        base = _PLACE[word[:place.start()]]
        matches += [Match(b.reading(), 80) for b in headwords.by_word(base)]
    direct = _DIRECT_ENDINGS.search(word)
    if direct and direct.start() >= 2:
        for b in headwords.by_word(word[:direct.start()]):
            if not b.is_form:
                matches.append(Match(b.reading(), 74))
    if word.endswith("ी") and "क" <= word[-2:-1] <= "ह":
        # परत → परती: an adverb with the सप्तमी ई.
        for b in headwords.by_word(word[:-1]):
            if b.pos == {POSTag.ADVERB}:
                reading = b.reading()
                reading.vibhakti = VibhaktiType.SAPTAMI
                matches.append(Match(reading, 68 if b.verified else 60))
    if word.endswith("ं") and not matches:  # colloquial ं for ए: वरतं, मागं
        matches += [Match(b.reading(), 64) for b in headwords.by_word(word[:-1] + "े")]
    return matches


def _ish(word: str, headwords: Headwords) -> List[Match]:
    for suffix in _ISH:
        host = word[:-len(suffix)]
        if word.endswith(suffix) and len(host) >= 3:
            for base in headwords.by_word(host):
                if not base.is_known(POSTag.VERB):
                    return [Match(base.reading(), 86 if base.verified else 62)]
            if host[-1] in "ीे":
                return [
                    Match(m.reading, 62) for m in _match_all(host, headwords)
                    if m.reading.pos == POSTag.ADJECTIVE
                ]
    return []


def _reduplicated(word: str) -> str:
    """फुलाफुलांत → फुलांत, क्षणाक्षणावर → क्षणावर; "" if not doubled."""
    for i in range(3, len(word) - 2):
        first, second = word[:i], word[i:]
        bare = re.sub(r"[ािीुूेो]$", "", first)
        if len(bare) >= 2 and second.startswith(bare):
            return second
    return ""


def _compound(word: str, headwords: Headwords) -> List[Match]:
    """Compounds whose halves are both inflected: हालीचाली, हिरवीपिवळी.

    Both halves must carry the same ending, and either the whole compound is a
    dictionary word (हालचाल) or both halves are words in -आ that can be
    adjectives, at least one of them known to be (हिरवा + पिवळा).
    """
    for i in range(3, len(word) - 2):
        first, second = word[:i], word[i:]
        sign = next((e for e in ("्या", "ा", "ी", "े") if first.endswith(e)), None)
        if sign is None or not "अ" <= second[0] <= "ह":
            continue
        stem = first[:-len(sign)]
        if len(stem) < 2:
            continue
        found = [
            m for m in _match_all(stem + second, headwords)
            if m.reading.pos == POSTag.NOUN and m.reading.lemma.startswith(stem)
            and second.startswith(m.reading.lemma[len(stem):] + sign)
            and len(m.reading.lemma) >= len(stem) + 2
        ]
        if found:
            return found
        left = headwords.by_word(stem + "ा")
        right = headwords.by_word(second[:-len(sign)] + "ा")
        if not second.endswith(sign) or not left or not right:
            continue
        both = (left[0], right[0])
        if all(h.may_be(POSTag.ADJECTIVE) for h in both) and any(
            h.is_known(POSTag.ADJECTIVE) for h in both
        ):
            lemma = left[0].word + right[0].word
            return [
                Match(replace(m.reading, lemma=lemma, base_forms=[left[0].word, right[0].word]),
                      m.score - 5)
                for m in match_adjective(second, right[0].word, POSTag.ADJECTIVE)
            ]
    return []


def analyze(word: str, adapter: DictionaryAdapter) -> List[Match]:
    """All verified readings of `word`, best first. Empty if there are none."""
    headwords = adapter.headwords()
    matches = _match_all(word, headwords) + _particular(word, headwords)
    host = word
    penalty = 0
    while True:  # च, ही, तरी: analyse what they are attached to
        particle = next((p for p in _PARTICLES if host.endswith(p)), None)
        if particle is None or sum("अ" <= c <= "ह" for c in host[:-len(particle)]) < 2:
            break
        host = host[:-len(particle)]
        penalty += 4
        matches += [
            Match(b.reading(), 84 - penalty) for b in headwords.by_word(host) if not b.is_form
        ]
        matches += [Match(m.reading, m.score - penalty) for m in
                    _match_all(host, headwords) + _particular(host, headwords)]
    ish = _ish(word, headwords)
    if ish and (not matches or ish[0].score > 80):
        matches += ish
    if not matches:
        matches = _compound(word, headwords)
    if not matches:
        second = _reduplicated(word)
        if second:
            matches = [Match(m.reading, m.score - 10) for m in _match_all(second, headwords)]
            matches += [Match(b.reading(), 65) for b in headwords.by_word(second)]
    if not matches and re.search(r"[क-ह]या", word):  # वारयाची for वाऱ्याची
        respelled = re.sub(r"([क-ह])या", r"\1्या", word)
        matches = [Match(m.reading, m.score - 15) for m in _match_all(respelled, headwords)]
    # Best score first. For equal scores a noun goes first (गावा: गाव, not गाणे),
    # except with -ेना, the negative verb (आवरेना); then the longer base.
    noun_first = not word.endswith("ेना")
    matches.sort(key=lambda m: (
        -m.score, noun_first and m.reading.pos != POSTag.NOUN, -len(m.reading.lemma)
    ))
    return matches


def lemmas(matches: List[Match], margin: int = 12) -> List[Tuple[str, int]]:
    """Distinct lemmas whose best score is within `margin` of the top one."""
    best: Dict[str, int] = {}
    for m in matches:
        best.setdefault(m.reading.lemma, m.score)
    top = matches[0].score if matches else 0
    return [(lemma, s) for lemma, s in best.items() if s >= top - margin]
