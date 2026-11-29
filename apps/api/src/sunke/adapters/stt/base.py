"""Speech-to-text interface. Implementations: Sarvam (now), Wispr (when the key arrives)."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from sunke.config.languages import Language


class SttContext(BaseModel):
    """What we know about the answer we are about to hear.

    Providers use whatever they can: Wispr takes the question as the last assistant message and
    the hints as its dictionary; Sarvam takes the hints as keyterms.
    """

    model_config = ConfigDict(frozen=True)

    question: str | None = None  # the line the agent just spoke
    hints: tuple[str, ...] = Field(default=(), max_length=50)  # options, example values


class Transcript(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str
    detected_language: str | None
    provider: str
    latency_ms: int

    @property
    def is_empty(self) -> bool:
        return not self.text.strip()


class SpeechToText(Protocol):
    name: str

    async def transcribe(
        self, wav: bytes, language: Language, context: SttContext | None = None
    ) -> Transcript:
        """Transcribe 16 kHz mono 16-bit WAV spoken in `language`."""
        ...
