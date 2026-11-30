"""LLM interface: ask for a structured answer, optionally with images."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import BaseModel


@dataclass(frozen=True)
class TextPart:
    text: str


@dataclass(frozen=True)
class ImagePart:
    data: bytes
    media_type: Literal["image/png", "image/jpeg"] = "image/png"


ContentPart = TextPart | ImagePart


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int
    latency_ms: int


class LLM(Protocol):
    async def structured[T: BaseModel](
        self,
        *,
        model: str,
        system: str,
        content: Sequence[ContentPart],
        schema: type[T],
        max_tokens: int = 4096,
        screen_for_sensitive: bool = True,
        thinking: bool = True,
    ) -> tuple[T, Usage]:
        """Return an instance of the pydantic `schema` filled in by the model.

        `screen_for_sensitive` refuses to send text holding an Aadhaar/PAN/number-like value. Turn
        it off only for reading a blank form, whose printed text (helplines, form numbers) is
        public and trips the number patterns; never for anything a user said.
        """
        ...
