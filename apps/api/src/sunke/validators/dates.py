"""Dates: reading a spoken or transcribed date, and validating it.

STT (Sarvam) returns dates like "15 मार्च 1980।" (digits plus a native-script month name), so this
module reads digits and month names rather than number words. When it cannot read a date it says
which parts are missing so the agent can ask for day, month and year one at a time.

Month spellings were written by Claude from general knowledge, not checked by native speakers
(except March, which is confirmed against real STT output for every language in the live suite).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from sunke.text import tokenize
from sunke.validators.digits import ascii_digits
from sunke.validators.english_numbers import words_to_digits
from sunke.validators.result import Reason, ValidationResult

# Each language: 12 entries, month 1 first; spellings separated by spaces.
_MONTHS: dict[str, tuple[str, ...]] = {
    "en": (
        "january jan",
        "february feb",
        "march mar",
        "april apr",
        "may",
        "june jun",
        "july jul",
        "august aug",
        "september sep sept",
        "october oct",
        "november nov",
        "december dec",
    ),
    "hi": (
        "जनवरी",
        "फरवरी फ़रवरी",
        "मार्च",
        "अप्रैल",
        "मई",
        "जून",
        "जुलाई",
        "अगस्त",
        "सितंबर सितम्बर",
        "अक्टूबर अक्तूबर",
        "नवंबर नवम्बर",
        "दिसंबर दिसम्बर",
    ),
    "mr": (
        "जानेवारी",
        "फेब्रुवारी",
        "मार्च",
        "एप्रिल",
        "मे",
        "जून",
        "जुलै",
        "ऑगस्ट",
        "सप्टेंबर",
        "ऑक्टोबर",
        "नोव्हेंबर",
        "डिसेंबर",
    ),
    "ta": (
        "ஜனவரி",
        "பிப்ரவரி",
        "மார்ச்",
        "ஏப்ரல்",
        "மே",
        "ஜூன்",
        "ஜூலை",
        "ஆகஸ்ட்",
        "செப்டம்பர்",
        "அக்டோபர்",
        "நவம்பர்",
        "டிசம்பர்",
    ),
    "bn": (
        "জানুয়ারি",
        "ফেব্রুয়ারি",
        "মার্চ",
        "এপ্রিল",
        "মে",
        "জুন",
        "জুলাই",
        "আগস্ট",
        "সেপ্টেম্বর",
        "অক্টোবর",
        "নভেম্বর",
        "ডিসেম্বর",
    ),
    "te": (
        "జనవరి",
        "ఫిబ్రవరి",
        "మార్చి",
        "ఏప్రిల్",
        "మే",
        "జూన్",
        "జూలై",
        "ఆగస్టు",
        "సెప్టెంబర్",
        "అక్టోబర్",
        "నవంబర్",
        "డిసెంబర్",
    ),
    "kn": (
        "ಜನವರಿ",
        "ಫೆಬ್ರವರಿ",
        "ಮಾರ್ಚ್",
        "ಏಪ್ರಿಲ್",
        "ಮೇ",
        "ಜೂನ್",
        "ಜುಲೈ",
        "ಆಗಸ್ಟ್",
        "ಸೆಪ್ಟೆಂಬರ್",
        "ಅಕ್ಟೋಬರ್",
        "ನವೆಂಬರ್",
        "ಡಿಸೆಂಬರ್",
    ),
    "ml": (
        "ജനുവരി",
        "ഫെബ്രുവരി",
        "മാർച്ച്",
        "ഏപ്രിൽ",
        "മേയ്",
        "ജൂൺ",
        "ജൂലൈ",
        "ഓഗസ്റ്റ്",
        "സെപ്റ്റംബർ",
        "ഒക്ടോബർ",
        "നവംബർ",
        "ഡിസംബർ",
    ),
    "gu": (
        "જાન્યુઆરી",
        "ફેબ્રુઆરી",
        "માર્ચ",
        "એપ્રિલ",
        "મે",
        "જૂન",
        "જુલાઈ",
        "ઑગસ્ટ ઓગસ્ટ",
        "સપ્ટેમ્બર",
        "ઑક્ટોબર ઓક્ટોબર",
        "નવેમ્બર",
        "ડિસેમ્બર",
    ),
    "pa": (
        "ਜਨਵਰੀ",
        "ਫ਼ਰਵਰੀ ਫਰਵਰੀ",
        "ਮਾਰਚ",
        "ਅਪ੍ਰੈਲ ਅਪਰੈਲ",
        "ਮਈ",
        "ਜੂਨ",
        "ਜੁਲਾਈ",
        "ਅਗਸਤ",
        "ਸਤੰਬਰ",
        "ਅਕਤੂਬਰ",
        "ਨਵੰਬਰ",
        "ਦਸੰਬਰ",
    ),
    "or": (
        "ଜାନୁଆରୀ",
        "ଫେବୃଆରୀ",
        "ମାର୍ଚ୍ଚ",
        "ଅପ୍ରେଲ",
        "ମେ",
        "ଜୁନ",
        "ଜୁଲାଇ",
        "ଅଗଷ୍ଟ",
        "ସେପ୍ଟେମ୍ବର",
        "ଅକ୍ଟୋବର",
        "ନଭେମ୍ବର",
        "ଡିସେମ୍ବର",
    ),
}


def _norm(token: str) -> str:
    return unicodedata.normalize("NFC", token).lower()


def _month_lookup() -> dict[str, int]:
    table: dict[str, int] = {}
    for names in _MONTHS.values():
        for month, spellings in enumerate(names, start=1):
            for word in spellings.split():
                table[_norm(word)] = month
    return table


_MONTH_BY_WORD = _month_lookup()
_NUMERIC = re.compile(r"(?<!\d)(\d{1,2})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{4})(?!\d)")
_NUMBER = re.compile(r"\d+")


@dataclass(frozen=True)
class DateParse:
    day: int | None
    month: int | None
    year: int | None

    @property
    def missing(self) -> tuple[str, ...]:
        parts = (("day", self.day), ("month", self.month), ("year", self.year))
        return tuple(name for name, value in parts if value is None)

    @property
    def complete(self) -> bool:
        return not self.missing

    def iso(self) -> str | None:
        """ISO date if complete and a real calendar date, else None."""
        if self.day is None or self.month is None or self.year is None:
            return None
        try:
            return date(self.year, self.month, self.day).isoformat()
        except ValueError:
            return None


def parse_spoken_date(text: str) -> DateParse:
    """Read a date. Day-first, as in India: '05/03/1980' is 5 March 1980.

    Understands '15/03/1980', '15-3-1980', '15 March 1980', '15th March 1980', '15 मार्च 1980'.
    Two-digit years are treated as missing: guessing the century of a birth date is not safe.
    """
    cleaned = words_to_digits(ascii_digits(text))

    numeric = _NUMERIC.search(cleaned)
    if numeric:
        return DateParse(int(numeric.group(1)), int(numeric.group(2)), int(numeric.group(3)))

    month: int | None = None
    for word in tokenize(cleaned):
        found = _MONTH_BY_WORD.get(_norm(word))
        if found is not None:
            month = found
            break

    day: int | None = None
    year: int | None = None
    for match in _NUMBER.findall(cleaned):
        value = int(match)
        if len(match) == 4 and year is None:
            year = value
        elif len(match) <= 2 and 1 <= value <= 31 and day is None:
            day = value
    return DateParse(day, month, year)


def validate_date(
    raw: str,
    *,
    today: date,
    not_future: bool = False,
    min_year: int = 1900,
) -> ValidationResult:
    """Validate a date given as ISO ('1980-03-15') or in any form `parse_spoken_date` reads.

    `today` is passed in, never read from the clock, so results are reproducible.
    """
    text = raw.strip()
    if not text:
        return ValidationResult.invalid(Reason.EMPTY)

    iso = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text)
    parsed = (
        DateParse(int(iso.group(3)), int(iso.group(2)), int(iso.group(1)))
        if iso
        else parse_spoken_date(text)
    )
    if not parsed.complete:
        return ValidationResult.invalid(Reason.NOT_A_DATE)
    value = parsed.iso()
    if value is None:
        return ValidationResult.invalid(Reason.IMPOSSIBLE_DATE)
    as_date = date.fromisoformat(value)
    if not_future and as_date > today:
        return ValidationResult.invalid(Reason.FUTURE_DATE)
    if as_date.year < min_year:
        return ValidationResult.invalid(Reason.TOO_OLD)
    return ValidationResult.valid(value)
