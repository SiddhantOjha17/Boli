"""Text-to-speech interface. Implementation: Sarvam Bulbul. Others can be added behind this."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict

from sunke.config.languages import Language


class Speech(BaseModel):
    model_config = ConfigDict(frozen=True)

    wav: bytes
    sample_rate: int
    provider: str
    latency_ms: int
    characters: int


class TextToSpeech(Protocol):
    name: str

    async def synthesize(
        self, text: str, language: Language, *, sample_rate: int = 22_050
    ) -> Speech:
        """Speak `text` (written in `language`'s script) and return WAV audio."""
        ...
