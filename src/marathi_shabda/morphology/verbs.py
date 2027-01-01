"""
Verb forms, built forwards from an infinitive.

`match_verb` tells whether a word is a form of a given verb: करणे gives करतो,
केला, करून, करावे, करणारा, केल्यावर and so on.
"""

from functools import lru_cache
from typing import Dict, FrozenSet, Iterator, List, NamedTuple, Optional, Set, Tuple

from marathi_shabda.models import POSTag, WordReading
from marathi_shabda.morphology.endings import AGREEMENT, OBLIQUE, Ending, build_endings, reported_cases
from marathi_shabda.morphology.nouns import Match
from marathi_shabda.morphology.spelling import fold, spelling_penalty

_AGREE = tuple(AGREEMENT) + ("्या", "िया")


class _Stems(NamedTuple):
    """The stems a verb builds its forms on."""
    plain: Tuple[str, ...]      # + तो, णे, णार        (कर-, ये-)
    vowel: Tuple[str, ...]      # + ून, ेल, ू          (कर-; empty for ये-)
    purpose: Tuple[str, ...]    # + यला, वे             (करा-, या-, द्या-)
    past: Tuple[str, ...]       # + ा, ी, े             (केल-, आल-)


_PURPOSE = {
    "ये": ("या",), "दे": ("द्या",), "घे": ("घ्या",), "ने": ("न्या",),
    "हो": ("व्हा", "होया"), "पि": ("प्या",), "पी": ("प्या",), "भि": ("भ्या",),
    "पाह": ("पाहा", "पहा"), "राह": ("राहा", "रहा"), "वाह": ("वाहा", "वहा"),
}
_PAST = {
    "कर": "केल", "जा": "गेल", "ये": "आल", "हो": "झाल जाल जाहल", "दे": "दिल दिधल",
    "घे": "घेतल", "ने": "नेल", "मर": "मेल", "पि": "प्याल", "पी": "प्याल",
    "खा": "खाल्ल", "भि": "भ्याल", "गा": "गायल गाइल", "माग": "मागितल",
    "सांग": "सांगितल", "बघ": "बघितल", "म्हण": "म्हणाल म्हटल म्हंटल म्हणितल",
    "घाल": "घातल", "धु": "धुतल", "बस": "बसल बैसल बैसियेल", "निघ": "निघाल",
    "पाह": "पाहिल", "राह": "राहिल", "वाह": "वाहिल वाहिल", "लिहि": "लिहिल",
    "शिव": "शिवल शिवल", "ऐक": "ऐकल", "हाण": "हाणल", "न्हा": "न्हाल",
}
# Forms of असणे and नसणे that no stem gives.
_FIXED: Dict[str, str] = {
    "असणे": "आहे आहेस आहेत आहोत आहात आहा आहो असे असो होता होती होते होतो होत्या होतं "
            "होतास होतीस होतात",
    "नसणे": "नाहीस नाहीत नाहीये नव्हता नव्हती नव्हते नव्हतो नव्हत्या नव्हतं नव्हतास "
            "नव्हतीस नसे नसो",
    "होणे": "होय व्हा",
    "जाणे": "जाय",
}

# After any stem: habitual, present, conditional.
_PRESENT = (
    "तो ती ते तोस तेस तीस तात ता तां तं त तोय तेय तंय तास तसे तसें ताना तांना तच "
    "त्या शी शीस शिल शील तील तिल तेत"
).split()
# After a consonant stem.
_CONSONANT = (
    "ेन ेल ाल ील ीन ू ूं ो ोत ूत ून ुन ूनि ुनि ुनी ूनी ुनिया ूनिया ोनि ोनी ोनिया "
    "ऊन ऊनि ऊनी उनि ीना ेना ेनात ेनासा ेनासे ेनाशी ूदे ूदेत ुदे ुदेत ीती ित िता ितां ितो िते "
    "ितात ितील ितसे ताच"
).split()
# After a vowel stem (ये, जा, हो).
_VOWEL = (
    "ईन ईल इन इल ऊ ऊं वू ऊन उन ऊनि उनि ऊनी उनी ऊनिया उनिया वून वुन वूनि वूनी वुनी "
    "वोनि ऊत ऊदे ऊदेत उदे उदेत ईना ईनात ईनासा ओ वो ओत वोत ई"
).split()
# After the purpose stem: must/should, in order to.
_PURPOSE_ENDINGS = (
    ["यला", "यास", "यासी", "या", "यासाठी", "यास्तव", "वया", "वयास", "वयाला", "वं", "वेत",
     "वीत", "व्यात", "वास", "वीस", "वेस", "लाच"]
    + ["व" + e for e in _AGREE] + ["यच" + e for e in _AGREE]
)
_PAST_PERSON = "ास ीस ेस ात ीत ोत ेत ंत ंस ्यास ्यात ीसे ासे ेसे ेलं".split()


def _stems(root: str) -> _Stems:
    past = list(_PAST.get(root, "").split())
    if root == "लिहि":
        return _Stems(("लिहि", "लिही"), ("लिह",), ("लिहा",), ("लिहिल", "लिहील"))
    if root in ("अस", "नस"):
        return _Stems((root,), (root,), (root + "ा",), (root + "ल",))
    if root[-1] in "ािीुूेो":
        rare = root[-1] in "िु" and len(root) == 2 and root not in ("पि", "भि", "धु")
        purpose = () if rare else _PURPOSE.get(root, (root,))
        regular = [root + "ल", root + "यल", root + "यील"] if not past else []
        return _Stems((root,), (), purpose, tuple(past + regular))
    plain = [root]
    if root in ("पाह", "राह", "वाह"):
        plain.append(root[0] + "ह")
    if root == "बस":
        plain.append("बैस")
    vowel = tuple(plain)
    regular = [root + "ल", root + "ाल", root + "िल", root + "ियेल", root + "ियल"]
    if root.endswith("व"):  # लपविले, दाखवितो
        regular.append(root[:-1] + "विल")
    if root in ("कर", "जा", "मर", "माग", "सांग"):
        regular = []
    return _Stems(tuple(plain), vowel, _PURPOSE.get(root, (root + "ा",)), tuple(past + regular))


@lru_cache(maxsize=1)
def _nominal_endings() -> Dict[str, Ending]:
    """Endings on an oblique participle or infinitive: केल्या-वर, करण्या-साठी."""
    from marathi_shabda.morphology.nouns import _noun_endings
    return _noun_endings()


@lru_cache(maxsize=2048)
def verb_forms(infinitive: str) -> Dict[str, int]:
    """Every form of the verb that takes no further ending, with its score."""
    root = infinitive[:-2]
    forms: Dict[str, int] = {}

    def add(form: str, score: int = 80) -> None:
        if score > forms.get(form, 0):
            forms[form] = score

    stems = _stems(root)
    for stem in stems.plain:
        for e in _PRESENT:
            add(stem + e)
        for e in ("णार", "णं", "णें", "ण", "णेच"):
            add(stem + e, 76)
        for e in _AGREE:
            add(stem + "णार" + e)
        add(stem + "णाऱ्या")
        add(stem + "णार्या")
        add(stem + "ण्या")
        add(stem, 55)  # imperative
    for stem in stems.vowel:
        for e in _CONSONANT:
            add(stem + e)
        add(stem + "ीत", 70)  # उधळीत, but also गाडीत from गाडी
        add(stem + "े", 65)   # old present: पडे, वसे
        add(stem + "ू", 66)
        add(stem + "ी", 58)   # old past habitual: करी, सोडी
        # करा is an everyday word; पाना, चुका are more often nouns.
        add(stem + "ा", 72 if root == "कर" else 50)
    if not stems.vowel:
        for e in _VOWEL:
            add(root + e)
        add(root + "ई", 66)
        add(root + "वा", 50)
    for stem in stems.purpose:
        for e in _PURPOSE_ENDINGS:
            add(stem + e)
        add(stem, 50)
    if not stems.vowel and root in stems.purpose:
        forms[root + "वा"] = 56  # गावा, जावा are also nouns
    for stem in stems.past:
        for e in _AGREE:
            add(stem + e, 79)
            add(stem + "ेल" + e, 79)
        for e in _PAST_PERSON:
            add(stem + e, 79)
    for form in _FIXED.get(infinitive, "").split():
        add(form)
    forms.pop(infinitive, None)
    return forms


@lru_cache(maxsize=2048)
def _folded_forms(infinitive: str) -> Dict[str, Tuple[str, int]]:
    folded: Dict[str, Tuple[str, int]] = {}
    for form, score in verb_forms(infinitive).items():
        key = fold(form)
        if key not in folded or score > folded[key][1]:
            folded[key] = (form, score)
    return folded


@lru_cache(maxsize=2048)
def _nominal_stems(infinitive: str) -> Tuple[str, ...]:
    """Oblique stems that take case endings and postpositions."""
    stems = _stems(infinitive[:-2])
    result: List[str] = []
    for stem in stems.plain:
        result += [stem + s for s in ("ण्या", "णाऱ्या", "णार्या", "णाऱ्यां", "णार्यां", "त्या", "त्यां")]
    for stem in stems.past:
        result += [stem + s for s in ("्या", "्यां", "ेल्या", "ेल्यां")]
    for stem in stems.vowel:
        result.append(stem + "िण्या")  # old करिणे, प्राशिणे
    for stem in stems.purpose:
        result += [stem + s for s in ("व्या", "यच्या", "या")]
    return tuple(result)


def match_verb(word: str, infinitive: str) -> Iterator[Match]:
    """Yield the readings of `word` as a form of the verb `infinitive`."""
    def reading(**extra) -> WordReading:
        return WordReading(
            lemma=infinitive, pos=POSTag.VERB, base_forms=[infinitive], **extra
        )

    folded = fold(word)
    score = verb_forms(infinitive).get(word)
    if score is None and folded in _folded_forms(infinitive):
        form, score = _folded_forms(infinitive)[folded]
        score -= spelling_penalty(form, word)
    if score is not None:
        yield Match(reading(), score)
        return
    endings = _nominal_endings()
    for stem in _nominal_stems(infinitive):
        for candidate, text, penalty in ((stem, word, 0), (fold(stem), folded, 10)):
            if text.startswith(candidate):
                ending = endings.get(text[len(candidate):])
                if ending:
                    for vibhakti in reported_cases(ending):
                        yield Match(
                            reading(vibhakti=vibhakti, postposition=ending.postposition),
                            80 - penalty,
                        )
                    return
