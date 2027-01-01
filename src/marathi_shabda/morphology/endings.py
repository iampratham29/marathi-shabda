"""
Endings shared by pronouns, nouns and verbal nouns.

Two kinds are kept apart: case endings (विभक्ती प्रत्यय: ला, ने, चा) and
postpositions (शब्दयोगी अव्यय: वर, साठी, पासून).
"""

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from marathi_shabda.models import GenderType, NumberType, VibhaktiType

# Every postposition is reported as `postposition`. When this is True the
# vibhakti it stands in for is reported as well (पाण्यावर → सप्तमी), as the
# library has always done. Set it to False to treat them as शब्दयोगी only.
POSTPOSITIONS_AS_VIBHAKTI = True

_V = VibhaktiType
_SG, _PL = NumberType.SINGULAR, NumberType.PLURAL
_M, _F, _N = GenderType.MASCULINE, GenderType.FEMININE, GenderType.NEUTER

Cases = Tuple[VibhaktiType, ...]
DATIVE: Cases = (_V.CHATURTHI, _V.DVITIYA)  # -ला, -स, -ना serve both


# True case endings (विभक्ती प्रत्यय).
_CASE_ENDINGS: Tuple[Tuple[str, Cases], ...] = (
    ("ला स ना नां ते तें", DATIVE),
    ("सी", DATIVE + (_V.TRUTIYA,)),
    ("ने नें नं नी नीं शी शीं", (_V.TRUTIYA,)),
    ("हून हुन हूनि हुनि हुनी हुनिया तून तुन तूनि तुनि तुनी", (_V.PANCHAMI,)),
    ("त", (_V.SAPTAMI,)),
)

# Postpositions (शब्दयोगी अव्यय), grouped by the case they stand in for.
_POSTPOSITIONS: Dict[VibhaktiType, str] = {
    _V.CHATURTHI: (
        "लागी लागीं लागून लागुनी साठी साठीं करता करिता "
        "करीता प्रती प्रत स्तव कारणे कारणें खातर खातीर"
    ),
    _V.TRUTIYA: (
        "कडून कडुन कडूनि कडुनि कडुनी करवी द्वारे मुळे मुळें "
        "सह सहित सकट सोबत सवे सवें संगे संगें संगं संगती बरोबर विना विण वीण वाचून वाचुन "
        "वाचूनि वाचुनि वाचुनी वाचोनि वाचोनी शिवाय खेरीज तर्फे वतीने"
    ),
    _V.PANCHAMI: (
        "पासून पासुन पासूनि पासुनि पासुनी पासोनि पासोनी "
        "पेक्षा वरून वरुन वरुनी मधून मधुन मधुनी खालून मागून "
        "पुढून समोरून जवळून आतून आडून"
    ),
    _V.SAPTAMI: (
        "आत तील आतील मध्ये मध्यें मधे मधी मधील वर वरी वरि वरती वरील कडे कडें कड कडील "
        "पाशी पाशीं पासी पाठी पाठीमागे जवळ जवळी जवळील खाली खालील पुढे पुढें पुढील मागे मागें "
        "मागील समोर समोरील बाहेर भोवती भवती सभोवती नंतर आधी पूर्वी अगोदर पर्यंत दरम्यान "
        "विषयी विषयीं बद्दल संबंधी संदर्भात बाबत बाबतीत विरुद्ध ऐवजी प्रमाणे प्रमाणें परी परीस "
        "मते नुसार अनुसार निमित्त ठायी ठायीं अंगी पायी पायीं पोटी अंती अर्थी पैकी व्यतिरिक्त "
        "देखत समक्ष पलीकडे अलीकडे पल्याड अल्याड आड वाटे सम समान काठी गत वानी वाणी"
    ),
}

# Postpositions that themselves agree like an adjective (सारखा, सारखी, ...).
_AGREEING_POSTPOSITIONS: Dict[VibhaktiType, str] = {
    _V.TRUTIYA: "सारख जोग एवढ इतक",
    _V.SAPTAMI: (
        "तल मधल आतल वरच कडच कडल जवळच जवळल खालच पुढच मागच समोरच साठीच पासूनच "
        "पर्यंतच नंतरच बद्दलच विषयीच मुळच पुरत"
    ),
}

# Endings of possessives and pronominal adjectives (माझ-ा, कोणत-ी), with the
# number and gender each one marks. None marks the सामान्यरूप (oblique).
AGREEMENT: Dict[str, Tuple[Tuple[NumberType, GenderType], ...]] = {
    "ा": ((_SG, _M),),
    "ो": ((_SG, _M),),
    "ी": ((_SG, _F), (_PL, _N)),
    "े": ((_PL, _M), (_SG, _N)),
    "ं": ((_SG, _N),),
    "ें": ((_SG, _N),),
    "ीं": ((_PL, _N),),
}
OBLIQUE = ("्या", "्यां", "िया")


@dataclass(frozen=True)
class Ending:
    cases: Cases
    postposition: Optional[str] = None


def build_endings() -> Dict[str, Ending]:
    endings: Dict[str, Ending] = {}
    for text, cases in _CASE_ENDINGS:
        for suffix in text.split():
            endings[suffix] = Ending(cases)
    for vibhakti, text in _POSTPOSITIONS.items():
        for suffix in text.split():
            endings[suffix] = Ending((vibhakti,), suffix)
    for vibhakti, text in _AGREEING_POSTPOSITIONS.items():
        for stem in text.split():
            for e in tuple(AGREEMENT) + OBLIQUE:
                endings[stem + e] = Ending((vibhakti,), stem + "ा")
    return endings


def reported_cases(ending: Ending) -> Tuple[Optional[VibhaktiType], ...]:
    """The vibhaktis to report for an ending, following the switch above."""
    if ending.postposition is None or POSTPOSITIONS_AS_VIBHAKTI:
        return ending.cases
    return (None,)
