"""Claude, via the Anthropic SDK. Structured output is a forced tool call validated by pydantic."""

from __future__ import annotations

import base64
import time
from collections.abc import Sequence
from typing import Any

import anthropic
from anthropic import Omit, omit
from anthropic.types import ThinkingConfigDisabledParam, ThinkingConfigParam
from pydantic import BaseModel, ValidationError

from sunke.adapters.errors import ProviderError
from sunke.adapters.llm.base import ContentPart, TextPart, Usage
from sunke.privacy import Redactor, redactor


def _to_api_content(parts: Sequence[ContentPart]) -> list[dict[str, Any]]:
    content: list[dict[str, Any]] = []
    for part in parts:
        if isinstance(part, TextPart):
            content.append({"type": "text", "text": part.text})
        else:
            content.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": part.media_type,
                        "data": base64.b64encode(part.data).decode("ascii"),
                    },
                }
            )
    return content


class ClaudeLLM:
    name = "anthropic"

    def __init__(self, api_key: str, *, hider: Redactor = redactor, max_retries: int = 2) -> None:
        self._client = anthropic.AsyncAnthropic(api_key=api_key, max_retries=max_retries)
        self._hider = hider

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
        # Privacy: text parts must hold no sensitive values. Images are the caller's concern
        # (a form scan is a blank form; a user's photo may not be, which the product accepts).
        if screen_for_sensitive:
            for part in content:
                if isinstance(part, TextPart):
                    self._hider.ensure_clean(part.text, destination="the LLM")
            self._hider.ensure_clean(system, destination="the LLM")

        thinking_setting: ThinkingConfigParam | Omit = (
            omit if thinking else ThinkingConfigDisabledParam(type="disabled")
        )
        start = time.perf_counter()
        try:
            message = await self._client.messages.parse(
                model=model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": _to_api_content(content)}],  # pyright: ignore[reportArgumentType]
                output_format=schema,
                thinking=thinking_setting,
            )
        except anthropic.APIStatusError as exc:
            transient = exc.status_code in (429, 500, 502, 503, 529)
            raise ProviderError(
                self.name, exc.message[:300], status=exc.status_code, transient=transient
            ) from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderError(self.name, "network error", transient=True) from exc
        except ValidationError as exc:
            detail = f"answer did not match the schema ({exc.error_count()} errors): {exc}"
            raise ProviderError(self.name, detail[:600]) from exc
        latency_ms = int((time.perf_counter() - start) * 1000)

        if message.stop_reason == "refusal":
            raise ProviderError(self.name, "the model declined this request")
        if message.stop_reason == "max_tokens":
            raise ProviderError(self.name, "answer was cut off: increase max_tokens")
        parsed = message.parsed_output
        if parsed is None:
            raise ProviderError(self.name, "model did not return the structured answer")
        usage = Usage(message.usage.input_tokens, message.usage.output_tokens, latency_ms)
        return parsed, usage
