"""Data models for marathi-pratham library."""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


class ScriptType(Enum):
    """Script detection types."""
    DEVANAGARI = "devanagari"
    ROMAN = "roman"
    UNKNOWN = "unknown"


class POSTag(Enum):
    """Part-of-speech tags (conservative)."""
    NOUN = "noun"  # नाम
    PRONOUN = "pronoun"  # सर्वनाम
    VERB = "verb"  # क्रियापद
    ADJECTIVE = "adjective"  # विशेषण
    ADVERB = "adverb"  # क्रियाविशेषण
    POSTPOSITION = "postposition"  # परसर्ग
    CONJUNCTION = "conjunction"  # उभयान्वयी अव्यय
    INTERJECTION = "interjection"  # केवलप्रयोगी अव्यय
    INDECLINABLE = "indeclinable"  # अव्यय
    NUMERAL = "numeral"  # संख्याविशेषण
    PARTICLE = "particle"  # निपात
    UNKNOWN = "unknown"


class VibhaktiType(Enum):
    """Vibhakti (case) types in Marathi grammar."""
    PRATHAMA = "प्रथमा"  # Nominative (कर्ता)
    DVITIYA = "द्वितीया"  # Accusative (कर्म)
    TRUTIYA = "तृतीया"  # Instrumental (करण)
    CHATURTHI = "चतुर्थी"  # Dative (संप्रदान)
    PANCHAMI = "पंचमी"  # Ablative (अपादान)
    SHASHTHI = "षष्ठी"  # Genitive (संबोधन)
    SAPTAMI = "सप्तमी"  # Locative (अधिकरण)
    SAMBODHANA = "संबोधन"  # Vocative


class KaalType(Enum):
    """Kāl (tense) types for verbs."""
    BHOOTKAAL = "भूतकाळ"  # Past tense
    VARTAMAANKAAL = "वर्तमानकाळ"  # Present tense
    BHAVISHYAKAAL = "भविष्यकाळ"  # Future tense


class NumberType(Enum):
    """Grammatical number (वचन)."""
    SINGULAR = "एकवचन"
    PLURAL = "अनेकवचन"


class GenderType(Enum):
    """Grammatical gender (लिंग)."""
    MASCULINE = "पुल्लिंग"
    FEMININE = "स्त्रीलिंग"
    NEUTER = "नपुंसकलिंग"


class PersonType(Enum):
    """Grammatical person (पुरुष)."""
    FIRST = "प्रथम पुरुष"
    SECOND = "द्वितीय पुरुष"
    THIRD = "तृतीय पुरुष"


@dataclass
class WordReading:
    """One way a word form can have been built from its lemma.

    Fields are None or empty where the form does not tell.
    """
    lemma: str
    pos: Optional[POSTag] = None
    vibhakti: Optional[VibhaktiType] = None
    number: Optional[NumberType] = None
    persons: List[PersonType] = field(default_factory=list)
    genders: List[GenderType] = field(default_factory=list)
    base_forms: List[str] = field(default_factory=list)  # e.g. तो, ती, ते
    postposition: Optional[str] = None  # शब्दयोगी अव्यय, e.g. साठी
    is_oblique: bool = False  # bare सामान्यरूप, as in त्या मुलाला


@dataclass
class DictionaryEntry:
    """Entry from the dictionary database."""
    roman_key: str
    devanagari: str
    english_meanings: List[str]
    marathi_definition: Optional[str] = None
    pos: Optional[POSTag] = None  # Future: when DB schema extended
    gender: Optional[str] = None  # Future
    number: Optional[str] = None  # Future
    source: Optional[str] = None  # Data source tag


@dataclass
class LemmaResult:
    """Result of lemma extraction."""
    original: str
    lemma: str
    confidence: float  # 0.0 to 1.0
    detected_vibhakti: Optional[VibhaktiType] = None
    ambiguous: bool = False
    candidates: List[str] = field(default_factory=list)
    explanation: str = ""
    pos: Optional[POSTag] = None
    number: Optional[NumberType] = None  # None if unknown or readings differ
    postposition: Optional[str] = None
    readings: List[WordReading] = field(default_factory=list)
    gloss_form: Optional[str] = None  # form whose meaning fits better than the lemma's


@dataclass
class LookupResult:
    """Result of dictionary lookup."""
    input: str
    normalized: str
    lemma: str
    english_meanings: List[str]
    marathi_definition: Optional[str]
    found: bool
    script_detected: ScriptType = ScriptType.UNKNOWN


@dataclass
class MorphologyResult:
    """Result of full morphological analysis."""
    input: str
    lemma: str
    pos: POSTag
    vibhakti: Optional[VibhaktiType] = None
    kaal: Optional[KaalType] = None
    confidence: float = 0.0
    ambiguous: bool = False
    explanation: str = ""
    number: Optional[NumberType] = None
    postposition: Optional[str] = None
    readings: List[WordReading] = field(default_factory=list)
