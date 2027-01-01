"""Three-step analysis of nouns, adjectives and verbs."""

import sqlite3
from pathlib import Path

import pytest

import marathi_shabda
from marathi_shabda import NumberType, POSTag, VibhaktiType, get_lemma, lookup_word
from marathi_shabda.dictionary import DictionaryAdapter
from marathi_shabda.morphology.nouns import match_noun
from marathi_shabda.morphology.verbs import match_verb

SG, PL = NumberType.SINGULAR, NumberType.PLURAL
V = VibhaktiType


@pytest.mark.parametrize(
    ("word", "base", "vibhakti", "number"),
    [
        ("भावनांचा", "भावना", V.SHASHTHI, PL),
        ("शब्दांचा", "शब्द", V.SHASHTHI, PL),
        ("जगाच्या", "जग", V.SHASHTHI, SG),
        ("डोळ्यांचे", "डोळा", V.SHASHTHI, PL),
        ("गळ्यात", "गळा", V.SAPTAMI, SG),
        ("पाण्याने", "पाणी", V.TRUTIYA, SG),
        ("नदीत", "नदी", V.SAPTAMI, SG),
        ("काळजाचा", "काळीज", V.SHASHTHI, SG),
        ("माणसांचे", "माणूस", V.SHASHTHI, PL),
        ("फुलांनी", "फूल", V.TRUTIYA, PL),
        ("राजाला", "राजा", V.CHATURTHI, SG),
        ("मुलाचा", "मुलगा", V.SHASHTHI, SG),
        ("धावेत", "धाव", V.SAPTAMI, SG),
    ],
)
def test_nouns(word, base, vibhakti, number):
    result = get_lemma(word)
    assert result.lemma == base
    assert result.detected_vibhakti == vibhakti
    assert result.number == number


@pytest.mark.parametrize(
    ("word", "base"),
    [
        ("दिसतात", "दिसणे"), ("जिंकल्यावर", "जिंकणे"), ("धावत", "धावणे"), ("केली", "करणे"),
        ("गेल्या", "जाणे"), ("आले", "येणे"), ("घ्यावे", "घेणे"), ("व्हायचे", "होणे"),
        ("ओढुनी", "ओढणे"), ("थांबेन", "थांबणे"), ("लपविले", "लपवणे"), ("झडणाऱ्या", "झडणे"),
        ("होतो", "होणे"), ("असताना", "असणे"), ("करा", "करणे"), ("भिजेना", "भिजणे"),
    ],
)
def test_verbs(word, base):
    result = get_lemma(word)
    assert result.lemma == base
    assert result.pos == POSTag.VERB


@pytest.mark.parametrize(
    ("word", "base"),
    [
        ("निळी", "निळा"), ("थोडे", "थोडा"), ("छोटासा", "छोटा"),       # adjectives
        ("तिथेच", "तिथे"), ("एकही", "एक"), ("आजचा", "आज"),           # particles, adverbs
        ("अजुन", "अजून"), ("ह्रदय", "हृदय"), ("आशा।", "आशा"),          # spelling
        ("क्षणाक्षणावर", "क्षण"),
    ],
)
def test_other_forms(word, base):
    assert get_lemma(word).lemma == base


def test_rebuild_rejects_a_word_that_gives_another_form():
    assert not list(match_noun("भावनांचा", "भवन"))
    assert list(match_noun("भवनांचा", "भवन"))
    assert not list(match_noun("धावत", "धाव"))
    assert list(match_verb("धावत", "धावणे"))


def test_headword_keeps_its_entry_and_shows_how_it_is_formed():
    result = get_lemma("घरी")
    assert result.lemma == "घरी"
    assert any(r.lemma == "घर" and r.vibhakti == V.SAPTAMI for r in result.readings)


def test_unknown_word_is_returned_unchanged():
    result = get_lemma("अज्ञातशब्द")
    assert (result.lemma, result.confidence) == ("अज्ञातशब्द", 0.0)


def test_word_without_meaning_is_found():
    result = lookup_word("विठ्ठलाचे")
    assert result.found
    assert result.english_meanings == []


def test_bulk_insert_keeps_base_words():
    adapter = DictionaryAdapter(db_path=":memory:")
    adapter.bulk_insert([{"devanagari": "राया", "meaning2": "king"}, {"devanagari": "पाण्यावर"}])
    assert adapter.exists("राया")
    assert not adapter.exists("पाण्यावर")


def test_headword_index_follows_inserts():
    adapter = DictionaryAdapter(db_path=":memory:")
    assert "चाचणी" not in adapter.headwords()
    adapter.insert_word({"devanagari": "चाचणी"})
    assert "चाचणी" in adapter.headwords()


def test_database_has_only_dictionary_tables():
    path = Path(marathi_shabda.__file__).parent / "data" / "dictionary.db"
    conn = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert tables == {"MarathiEnglish", "EnglishMarathi"}


@pytest.mark.parametrize("word, lemma", [
    ("गावा", "गाव"),            # a tie with गाणे goes to the noun
    ("आवरेना", "आवरणे"),        # but -ेना is the negative verb
    ("परती", "परत"),
    ("हालीचाली", "हालचाल"),
    ("हालीचालींना", "हालचाल"),
    ("हिरवीपिवळी", "हिरवापिवळा"),
    ("हिरव्यापिवळ्या", "हिरवापिवळा"),
    ("फुलाफुलांत", "फूल"),      # a doubled word is not a compound
    ("भार", "भार"),
    ("वरती", "वरती"),
    ("उराउरी", "उराउरी"),
])
def test_ties_adverbs_and_compounds(word, lemma):
    assert get_lemma(word).lemma == lemma


def test_unlisted_word_is_last_candidate_when_reading_is_weak():
    weak = get_lemma("काजळी")
    assert weak.lemma == "काजळ"
    assert weak.candidates[-1] == "काजळी"
    assert weak.ambiguous and weak.confidence < 0.9
    assert "घरातून" not in get_lemma("घरातून").candidates
