"""Turn a spoken email address into text: "ram dot kumar at the rate gmail dot com"."""

from __future__ import annotations

import re

# Longest phrases first so "at the rate of" is not eaten by "at".
_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    (r"at the rate of", "@"),
    (r"at the rate", "@"),
    (r"at sign", "@"),
    (r"एट द रेट", "@"),
    (r"एट", "@"),
    (r"\bat\b", "@"),
    (r"\bdot\b", "."),
    (r"डॉट", "."),
    (r"डोट", "."),
    (r"\bunderscore\b", "_"),
    (r"अंडरस्कोर", "_"),
    (r"\b(?:dash|hyphen|minus)\b", "-"),
    (r"हाइफन", "-"),
)


def normalize_spoken_email(text: str) -> str:
    """Replace spoken symbols and remove spaces. Input that is already an address is unchanged.

    The result still has to pass `validate_email`; this only undoes the speaking.
    """
    result = text.strip().lower()
    if "@" in result and " " not in result:
        return result
    for pattern, symbol in _REPLACEMENTS:
        result = re.sub(pattern, f" {symbol} ", result)
    return re.sub(r"\s+", "", result)
