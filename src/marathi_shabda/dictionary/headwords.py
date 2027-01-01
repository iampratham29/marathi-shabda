"""In-memory index of dictionary headwords, used to look for base words."""

import re
from dataclasses import dataclass
from typing import Dict, FrozenSet, Iterable, List, Optional, Tuple

from marathi_shabda.models import GenderType, POSTag, WordReading

_GENDERS = {"m": GenderType.MASCULINE, "f": GenderType.FEMININE, "n": GenderType.NEUTER}
# Meanings such as "plural of कावळा" mark an entry that is itself an inflected form.
_FORM_OF = re.compile(
    r"(?<!alternative )\b(plural|genitive|perfective|past|singular|oblique|form|dative|locative|"
    r"instrumental|ablative)\b.*\bof\b.*[\u0904-\u0939]"
)


@dataclass(frozen=True)
class Headword:
    """A dictionary word with what its entries say about it."""
    word: str
    pos: FrozenSet[POSTag] = frozenset()      # empty if not known
    genders: FrozenSet[GenderType] = frozenset()
    verified: bool = False                    # word type checked by hand
    is_form: bool = False                     # entry is an inflected form

    def is_known(self, pos: POSTag) -> bool:
        return pos in self.pos

    def may_be(self, pos: POSTag) -> bool:
        if pos == POSTag.VERB and self.word.endswith("णे") and not self.verified:
            return True  # entries often give only the noun: खेळणे "a toy"
        if self.pos:
            # A noun may be used as an adjective's base only if marked so, but
            # adjectives, numerals and adverbs do take case endings.
            return pos in self.pos or (
                pos == POSTag.ADJECTIVE and POSTag.NUMERAL in self.pos
            )
        return pos != POSTag.VERB

    @property
    def is_adjective(self) -> bool:
        return bool(self.pos) and self.pos <= {POSTag.ADJECTIVE, POSTag.NUMERAL}

    def reading(self) -> WordReading:
        pos = next(iter(self.pos)) if len(self.pos) == 1 else None
        return WordReading(
            lemma=self.word, pos=pos, genders=sorted(self.genders, key=lambda g: g.name),
            base_forms=[self.word],
        )


def _guess_pos(word: str, meaning: str) -> Optional[POSTag]:
    """Word type from the English meaning, where entries do not state it."""
    meaning = meaning.strip().lower()
    if word.endswith("णे") and meaning.startswith("to "):
        return POSTag.VERB
    if re.match(r"(a|an|the) \w", meaning):
        return POSTag.NOUN
    return None


class Headwords:
    """Headwords by exact spelling and by folded spelling."""

    def __init__(self, rows: Iterable[Tuple]) -> None:
        # The morphology package imports the dictionary package, so not at the top.
        from marathi_shabda.morphology.spelling import fold

        grouped: Dict[str, List[Tuple]] = {}
        for word, meaning, pos, gender, verified in rows:
            if word and word.strip() and " " not in word.strip():
                grouped.setdefault(word.strip(), []).append(
                    (meaning or "", pos or "", gender or "", bool(verified))
                )
        # मोकळा is an adjective when the dictionary says so of मोकळे.
        for word, entries in list(grouped.items()):
            if word.endswith("े") and word[:-1] + "ा" in grouped and all(
                e[1] in ("adjective", "numeral") for e in entries
            ):
                base = grouped[word[:-1] + "ा"]
                grouped[word[:-1] + "ा"] = [
                    (m, p or "adjective", g, s) for m, p, g, s in base
                ]
        self._words: Dict[str, Headword] = {}
        self._folded: Dict[str, List[Headword]] = {}
        for word, entries in grouped.items():
            headword = self._merge(word, entries)
            self._words[word] = headword
            self._folded.setdefault(fold(word), []).append(headword)

    @staticmethod
    def _merge(word: str, entries: List[Tuple]) -> Headword:
        known, genders, forms, unknown = set(), set(), 0, False
        verified = any(e[3] for e in entries)
        for meaning, pos, gender, _verified in entries:
            tag = POSTag(pos) if pos in POSTag._value2member_map_ else None
            if tag in (None, POSTag.UNKNOWN):
                tag = _guess_pos(word, meaning)
            if tag is None:
                unknown = True
            else:
                known.add(tag)
            genders.update(_GENDERS[g] for g in gender.split(",") if g in _GENDERS)
            forms += bool(_FORM_OF.search(meaning))
        # Every noun reading needs a gender before genders can rule anything out.
        return Headword(
            word,
            frozenset() if unknown and not verified else frozenset(known),
            frozenset(genders),
            verified,
            forms > 0 and forms == len(entries),
        )

    def by_word(self, word: str) -> List[Headword]:
        return [self._words[word]] if word in self._words else []

    def by_fold(self, key: str) -> List[Headword]:
        return self._folded.get(key, [])

    def __contains__(self, word: str) -> bool:
        return word in self._words
