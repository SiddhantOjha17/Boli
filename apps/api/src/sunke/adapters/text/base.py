"""Transliteration and translation interfaces. Implementation: Sarvam."""

from __future__ import annotations

from typing import Protocol

from sunke.config.languages import Language


class Transliterator(Protocol):
    """Rewrites text in another script, keeping the sounds: a name, not its meaning."""

    async def transliterate(self, text: str, source: Language, target: Language) -> str: ...


class Translator(Protocol):
    """Rewrites text in another language, keeping the meaning."""

    async def translate(self, text: str, source: Language, target: Language) -> str: ...
