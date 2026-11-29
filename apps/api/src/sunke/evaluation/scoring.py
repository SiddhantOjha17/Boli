"""Scoring of speech-to-text output against what was said. Pure functions, no I/O."""

from __future__ import annotations

import re
import unicodedata
from typing import Literal

AnswerKind = Literal["name", "village", "date", "number", "yes", "no"]

# Languages use different digit glyphs; STT output may use any of them. Map all to 0-9.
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

_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)


def normalize_text(text: str) -> str:
    """NFC, lowercase, punctuation removed, whitespace collapsed. For comparing, never storing."""
    text = unicodedata.normalize("NFC", text).lower()
    text = _PUNCT.sub(" ", text)
    return " ".join(text.split())


def ascii_digits(text: str) -> str:
    """Replace native-script digits with 0-9."""
    return text.translate(_DIGIT_MAP)


def edit_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def char_error_rate(expected: str, got: str) -> float:
    """Edit distance over normalized characters, divided by expected length. 0 is perfect.

    Spaces are ignored: "Ram Kumar" vs "Ramkumar" is a spacing choice, not a recognition error.
    """
    ref = normalize_text(expected).replace(" ", "")
    hyp = normalize_text(got).replace(" ", "")
    if not ref:
        return 0.0 if not hyp else 1.0
    return edit_distance(ref, hyp) / len(ref)


def digits_in_order(expected_digits: str, got: str) -> bool:
    """True if the transcript's digits, ignoring separators and glyph style, equal the expected."""
    return re.sub(r"\D", "", ascii_digits(got)) == expected_digits


def date_matches(expected_groups: list[str], got: str) -> bool:
    """True if every expected digit group (e.g. day and year) appears as a whole number."""
    found = set(re.findall(r"\d+", ascii_digits(got)))
    return all(group in found for group in expected_groups)


def score_text(expected: str, got: str) -> float:
    """1.0 for a perfect transcript down to 0.0, as 1 - CER clipped at zero."""
    return max(0.0, 1.0 - char_error_rate(expected, got))
