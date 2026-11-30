"""Unicode-aware text helpers shared across the codebase.

Why this exists: Python's `\\w` and `str.isalnum` treat Indic vowel signs and viram marks
(Unicode category M*) as non-word characters, so `re.split(r"\\W+", "कुमार")` breaks a word into
pieces. Everything that splits or strips Indic text must use these helpers instead.
"""

from __future__ import annotations

import unicodedata

# Zero-width joiner / non-joiner shape conjuncts in Indic scripts and belong to the word.
_JOINERS = frozenset({"‌", "‍"})


def is_word_char(char: str) -> bool:
    """Letters, digits and combining marks (matras, viram, nukta) are part of a word."""
    return char.isalnum() or char in _JOINERS or unicodedata.category(char).startswith("M")


def tokenize(text: str) -> list[str]:
    """Split on anything that is not a word character, keeping Indic combining marks attached."""
    tokens: list[str] = []
    current: list[str] = []
    for char in text:
        if is_word_char(char):
            current.append(char)
        elif current:
            tokens.append("".join(current))
            current = []
    if current:
        tokens.append("".join(current))
    return tokens


def normalize(text: str) -> str:
    """NFC, lowercase, punctuation removed, whitespace collapsed. For comparing, never storing."""
    return " ".join(tokenize(unicodedata.normalize("NFC", text).lower()))


def detect_script(text: str) -> str | None:
    """The Unicode script most letters in `text` belong to (e.g. 'TAMIL', 'LATIN'), or None if the
    text has no letters. Digits and punctuation are ignored."""
    counts: dict[str, int] = {}
    for char in text:
        if not char.isalpha():
            continue
        try:
            script = unicodedata.name(char).split(" ")[0]
        except ValueError:
            continue
        counts[script] = counts.get(script, 0) + 1
    return max(counts, key=lambda s: counts[s]) if counts else None
