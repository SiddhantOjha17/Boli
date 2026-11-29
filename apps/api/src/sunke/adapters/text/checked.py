"""Transliteration with a built-in doubt flag.

Live testing of Sarvam transliteration (2026-11-29) found two failure modes that matter for
names on a legal form:
  * it can translate a name that is also a word: "Siddhant Ojha" -> Tamil gave "கோட்பாடு ஓஜா"
    ("theory Ojha");
  * it can invent an initial: "Murugan Selvaraj" -> "எஸ். முருகன் செல்வராஜ்".
So every transliteration is verified two ways, and anything doubtful is flagged so the agent makes
the user confirm it explicitly instead of trusting it silently.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from sunke.adapters.text.base import Transliterator
from sunke.config.languages import Language
from sunke.evaluation.scoring import char_error_rate
from sunke.text import detect_script, tokenize

# Legitimate spelling variants ("Sellaraj" / "Selvaraj") stay well under this; a mistranslation
# ("Kotpadu" for "Siddhant") is far over it.
MAX_ROUND_TRIP_CER = 0.45


class Transliteration(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str
    confident: bool
    reason: str | None = None  # why not confident, for logs and tests (never shown to the user)


async def transliterate_checked(
    engine: Transliterator,
    text: str,
    source: Language,
    target: Language,
    english: Language,
) -> Transliteration:
    result = await engine.transliterate(text, source, target)
    if result == text:
        return Transliteration(text=result, confident=True)  # already in the target script

    if len(tokenize(result)) != len(tokenize(text)):
        return Transliteration(text=result, confident=False, reason="word count changed")
    if detect_script(result) != target.script:
        return Transliteration(text=result, confident=False, reason="wrong script")

    # Round trip: write the result back in Latin letters and compare with the original's Latin
    # form. A faithful transliteration comes back sounding the same.
    original_latin = (
        text
        if detect_script(text) == "LATIN"
        else await engine.transliterate(text, source, english)
    )
    back_latin = (
        result if target.id == "en" else await engine.transliterate(result, target, english)
    )
    if char_error_rate(original_latin, back_latin) > MAX_ROUND_TRIP_CER:
        return Transliteration(text=result, confident=False, reason="round trip differs")
    return Transliteration(text=result, confident=True)
