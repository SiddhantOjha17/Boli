"""Scoring of speech-to-text output against what was said. Pure functions, no I/O."""

from __future__ import annotations

import re
from typing import Literal

from sunke.text import normalize as normalize_text
from sunke.validators.digits import ascii_digits

AnswerKind = Literal["name", "village", "date", "number", "yes", "no"]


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
