"""English number words to digits, for dates people type or say as words.

"fifteenth of March nineteen eighty" -> "15 of March 1980". Speech-to-text normally returns digits
already; this makes the typed fallback and unusual transcripts work too.
"""

from __future__ import annotations

import re

_ONES = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_CARDINAL = {word: i for i, word in enumerate(_ONES)}
_TENS_WORDS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_TENS = {word: 10 * (i + 2) for i, word in enumerate(_TENS_WORDS)}
_ORDINAL = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
    "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13,
    "fourteenth": 14, "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20, "thirtieth": 30,
}  # fmt: skip
_SCALE = {"hundred": 100, "thousand": 1000}
_WORD = re.compile(r"[A-Za-z]+")


def _kind(word: str) -> str | None:
    if word in _ORDINAL:
        return "ordinal"
    if word in _CARDINAL or word in _TENS:
        return "number"
    if word in _SCALE:
        return "scale"
    return None


def _small(words: list[str]) -> int | None:
    """0-99 from words like ['ninety', 'nine'] or ['seventeen']."""
    total = 0
    for word in words:
        if word in _TENS:
            total += _TENS[word]
        elif word in _CARDINAL or word in _ORDINAL:
            total += _CARDINAL.get(word, _ORDINAL.get(word, 0))
        else:
            return None
    return total if total < 100 else None


def _value(words: list[str]) -> int | None:
    if not words:
        return None
    # a year said in two halves: "nineteen eighty (five)", "twenty twenty"
    head = _CARDINAL.get(words[0], _TENS.get(words[0]))
    if head is not None and (13 <= head <= 19 or head == 20) and len(words) > 1:
        rest = _small(words[1:])
        if rest is not None and rest >= 10 and not any(w in _SCALE for w in words):
            return head * 100 + rest
    total = current = 0
    for word in words:
        if word in _SCALE:
            if word == "hundred":
                current = max(current, 1) * 100
            else:
                total += max(current, 1) * 1000
                current = 0
        else:
            current += _CARDINAL.get(word, _TENS.get(word, _ORDINAL.get(word, 0)))
    return total + current


def words_to_digits(text: str) -> str:
    """Replace runs of English number words with digits; leave everything else untouched. An
    ordinal ("first", "fifteenth") always ends a number, so "march first twenty twenty" reads as
    1 and 2020."""
    pieces = re.split(r"(\s+)", text)
    out: list[str] = []
    i = 0
    while i < len(pieces):
        piece = pieces[i]
        word = piece.lower().strip(",.")
        if _WORD.fullmatch(word) and _kind(word):
            run: list[str] = []
            j = i
            end = i
            while j < len(pieces):
                if pieces[j].isspace():
                    j += 1
                    continue
                w = pieces[j].lower().strip(",.")
                if w == "and" and run:
                    j += 1
                    continue
                if not (_WORD.fullmatch(w) and _kind(w)):
                    break
                run.append(w)
                j += 1
                end = j
                if _kind(w) == "ordinal":
                    break
            value = _value(run)
            if value is not None:
                out.append(str(value))
                i = end
                continue
        out.append(piece)
        i += 1
    return "".join(out)
