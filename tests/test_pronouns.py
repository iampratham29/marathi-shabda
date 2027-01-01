"""Pronoun forms: base pronoun, case, number, person and gender."""

import pytest

from marathi_shabda import (
    GenderType,
    NumberType,
    PersonType,
    POSTag,
    VibhaktiType,
    analyze_word,
    get_lemma,
    lookup_word,
)

FORMS = {
    "मी": "मी मला माझा माझी माझं माझ्या मज मजला मजसाठी म्या माझ्यावरीच माझ्याकडूनही माझ्याहुनि माझियाने",
    "तू": "तू तुला तुझे तुझ्याच तुज तुझवाचुनी तुझियामुळे तुझ्यासवे त्वा तूही तुं तु तूला",
    "आम्ही": "आम्ही आम्हाला आमचा आमुचे आमच्यासारखे आम्हां",
    "तुम्ही": "तुम्ही तुम्हाला तुमच्यापेक्षा तुम्हांस",
    "आपण": "आपण आपल्याला आपणास आपुले अपुल्या आपल्यातील आपापले",
    "तो": "तो ती ते त्या त्याला त्यांना त्यांच्या त्यांच्यामते तिने तिचे तिच्यासाठी तयांची तये तेणे त्यातच त्याहून तोच तेही",
    "हा": "हा ही हे या याच यांना ह्यांच्या हिला यासी यासाठी यापुढे हाच हि हेचि",
    "जो": "जो जी जे ज्या ज्यांचे ज्यास ज्याच्यात जिच्या जेणे",
    "कोण": "कोण कोणा कोणाचा कोणासाठी कवणाचा",
    "कोणी": "कोणी कुणी कुणि कुणाची कुणाच्याही कोणालाही कोणीतरी कुण्या",
    "काय": "काय कशाला कशाची कशासाठी कशामुळे",
    "काही": "काही काहीच काहींना काही।।",
    "किती": "किती कितीही कितीतरी",
    "स्वतः": "स्वतः स्वतःला स्वतःच्याच स्वत:चे",
    "असा": "असा अशी अशा असेच ऐसी",
    "कसा": "कशी कसं कैसे",
    "जसा": "जशी जसे",
    "इतका": "इतकेच इतक्या इतक्यात",
    "कोणता": "कोणता कोणत्या कोणतीही",
    "सर्व": "सर्व सर्वांना सर्वांचे",
    "सगळा": "सगळेच सगळ्यांना",
    "सारा": "सारेच साऱ्या साऱ्यांना",
    "एकमेक": "एकमेकांना एकमेकांच्या",
}


@pytest.mark.parametrize(
    ("word", "base"), [(w, base) for base, words in FORMS.items() for w in words.split()]
)
def test_base_pronoun(word, base):
    result = get_lemma(word)
    assert result.lemma == base
    assert result.pos == POSTag.PRONOUN


@pytest.mark.parametrize(
    "word", "यातना यान तीन तीस हीन जीत हातरी अशांत मजबूत कंस ऐंशी तयारी याचना सर्वस्व".split()
)
def test_lookalikes_are_not_pronouns(word):
    assert get_lemma(word).pos != POSTag.PRONOUN


def test_case_number_and_all_bases():
    result = get_lemma("त्यांच्या")
    assert result.detected_vibhakti == VibhaktiType.SHASHTHI
    assert result.number == NumberType.PLURAL
    assert result.readings[0].base_forms == ["तो", "ती", "ते"]
    assert result.readings[0].persons == [PersonType.THIRD]


def test_la_is_both_dative_and_accusative():
    cases = {r.vibhakti for r in get_lemma("तिला").readings}
    assert cases == {VibhaktiType.CHATURTHI, VibhaktiType.DVITIYA}
    assert get_lemma("तिला").readings[0].genders == [GenderType.FEMININE]


def test_postposition():
    assert get_lemma("माझ्यासाठी").postposition == "साठी"
    assert get_lemma("त्याला").postposition is None


@pytest.mark.parametrize(
    ("word", "other"),
    [("या", "येणे"), ("मजला", "मजला"), ("कोणाचा", "कोणी"), ("असे", "असणे"), ("जयाचा", "जय")],
)
def test_ambiguous_forms_list_the_other_word(word, other):
    result = get_lemma(word)
    assert result.ambiguous
    assert other in result.candidates


def test_particle_settles_kon_and_koni():
    assert get_lemma("कोणाला").ambiguous
    assert not get_lemma("कोणालाही").ambiguous


def test_meaning_is_that_of_the_form():
    assert lookup_word("त्यांचे").english_meanings[0] == "their"
    assert lookup_word("माझ्या").english_meanings[0] == "my"
    assert lookup_word("मजला").english_meanings[0] != "a floor"


def test_analyze_word_says_pronoun():
    assert analyze_word("त्यांना").pos == POSTag.PRONOUN
