"""Digits: native-script digit conversion, spoken digit words, and grouping for read-back."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from sunke.text import tokenize

# Languages write digits with different glyphs and STT may return any of them. Map all to 0-9.
_DIGIT_BLOCKS = (
    0x0966,  # Devanagari
    0x09E6,  # Bengali
    0x0A66,  # Gurmukhi
    0x0AE6,  # Gujarati
    0x0B66,  # Odia
    0x0BE6,  # Tamil
    0x0C66,  # Telugu
    0x0CE6,  # Kannada
    0x0D66,  # Malayalam
)
_DIGIT_MAP = {start + i: str(i) for start in _DIGIT_BLOCKS for i in range(10)}


def ascii_digits(text: str) -> str:
    """Replace native-script digits with 0-9."""
    return text.translate(_DIGIT_MAP)


# Spoken digit words per language, index = the digit. Several spellings per digit because STT
# output and speakers vary. English words are accepted in every language (people code-mix).
# Written by Claude; checked against Sarvam-generated clips in the live suite, not by native
# speakers. Anything unrecognised is reported back so the agent can ask again.
_EN = ("zero oh o", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
_WORDS: dict[str, tuple[str, ...]] = {
    "en": _EN,
    "hi": (
        "शून्य ज़ीरो जीरो ज़ीरो सिफर",
        "एक",
        "दो",
        "तीन",
        "चार",
        "पांच पाँच",
        "छह छः छे छै",
        "सात",
        "आठ",
        "नौ",
    ),
    "mr": ("शून्य", "एक", "दोन", "तीन", "चार", "पाच", "सहा", "सात", "आठ", "नऊ"),
    "ta": (
        "பூஜ்யம் சுழியம்",
        "ஒன்று",
        "இரண்டு",
        "மூன்று",
        "நான்கு",
        "ஐந்து",
        "ஆறு",
        "ஏழு",
        "எட்டு",
        "ஒன்பது",
    ),
    "bn": ("শূন্য", "এক", "দুই", "তিন", "চার", "পাঁচ", "ছয়", "সাত", "আট", "নয়"),
    "te": (
        "సున్నా",
        "ఒకటి",
        "రెండు",
        "మూడు",
        "నాలుగు",
        "ఐదు",
        "ఆరు",
        "ఏడు",
        "ఎనిమిది",
        "తొమ్మిది",
    ),
    "kn": (
        "ಸೊನ್ನೆ",
        "ಒಂದು",
        "ಎರಡು",
        "ಮೂರು",
        "ನಾಲ್ಕು",
        "ಐದು",
        "ಆರು",
        "ಏಳು",
        "ಎಂಟು",
        "ಒಂಬತ್ತು",
    ),
    "ml": (
        "പൂജ്യം",
        "ഒന്ന്",
        "രണ്ട്",
        "മൂന്ന്",
        "നാല്",
        "അഞ്ച്",
        "ആറ്",
        "ഏഴ്",
        "എട്ട്",
        "ഒമ്പത് ഒൻപത്",
    ),
    "gu": ("શૂન્ય", "એક", "બે", "ત્રણ", "ચાર", "પાંચ", "છ", "સાત", "આઠ", "નવ"),
    "pa": (
        "ਸਿਫ਼ਰ ਜ਼ੀਰੋ ਸਿਫਰ",
        "ਇੱਕ ਇੱਕ",
        "ਦੋ",
        "ਤਿੰਨ",
        "ਚਾਰ",
        "ਪੰਜ",
        "ਛੇ",
        "ਸੱਤ",
        "ਅੱਠ",
        "ਨੌਂ",
    ),
    "or": ("ଶୂନ୍ୟ", "ଏକ", "ଦୁଇ", "ତିନି", "ଚାରି", "ପାଞ୍ଚ", "ଛଅ", "ସାତ", "ଆଠ", "ନଅ"),
}
# "double nine" / "triple one": common when reading phone numbers aloud in India.
_MULTIPLIERS = {"double": 2, "triple": 3, "डबल": 2, "ट्रिपल": 3, "ट्रीपल": 3}


def _norm(token: str) -> str:
    return unicodedata.normalize("NFC", token).lower()


def _table(language_id: str) -> dict[str, str]:
    table: dict[str, str] = {}
    for words_by_digit in (_WORDS["en"], _WORDS.get(language_id, ())):
        for digit, spellings in enumerate(words_by_digit):
            for word in spellings.split():
                table[_norm(word)] = str(digit)
    return table


@dataclass(frozen=True)
class DigitParse:
    digits: str
    unrecognized: tuple[str, ...]


def parse_spoken_digits(text: str, language_id: str) -> DigitParse:
    """Turn what was said into digits.

    Accepts digits in any script ("98765 43210", "९८७६५"), digit words in the user's language or
    English, and "double"/"triple". Words it cannot read are returned in `unrecognized` so the
    caller can decide; filler like "my number is" lands there harmlessly because the validators
    still check length and checksum.
    """
    table = _table(language_id)
    out: list[str] = []
    unrecognized: list[str] = []
    repeat = 1
    for raw in tokenize(ascii_digits(text)):
        token = _norm(raw)
        if not token:
            continue
        if token.isdigit():
            out.append(token * repeat if repeat > 1 and len(token) == 1 else token)
            repeat = 1
        elif token in table:
            out.append(table[token] * repeat)
            repeat = 1
        elif token in _MULTIPLIERS:
            repeat = _MULTIPLIERS[token]
        else:
            unrecognized.append(token)
    return DigitParse("".join(out), tuple(unrecognized))


def group_digits(digits: str, size: int = 4) -> str:
    """Space-separated groups for reading a number aloud: '987654321012' -> '9876 5432 1012'."""
    if size < 1:
        raise ValueError("size must be positive")
    return " ".join(digits[i : i + size] for i in range(0, len(digits), size))
