"""Wispr Flow speech-to-text (REST).

Written from the published API contract (api-docs.wisprflow.ai, REST v2). It has NOT been run
against the real service yet: no key exists. The `wispr`-marked live tests exercise it as soon
as WISPR_API_KEY is set (milestone M8).
"""

from __future__ import annotations

import base64
import time
import uuid

import httpx
from pydantic import BaseModel

from sunke.adapters import http
from sunke.adapters.errors import UnsupportedLanguageError
from sunke.adapters.stt.base import SttContext, Transcript
from sunke.audio import require_speech_wav
from sunke.config.languages import Language


class _Response(BaseModel):
    text: str | None = None
    detected_language: str | None = None


class WisprSTT:
    name = "wispr"

    def __init__(self, api_key: str, base_url: str, client: httpx.AsyncClient | None = None):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client or http.make_client()

    @staticmethod
    def build_request(
        wav: bytes, language: Language, context: SttContext | None
    ) -> dict[str, object]:
        """The JSON body for POST /api. Public so tests can assert on the real payload."""
        if language.wispr_code is None:
            raise UnsupportedLanguageError("wispr", language.id)
        wispr_context: dict[str, object] = {"app": {"type": "ai"}}
        if context:
            if context.hints:
                wispr_context["dictionary_context"] = list(context.hints)
            if context.question:
                wispr_context["conversation"] = {
                    "id": str(uuid.uuid4()),
                    "messages": [{"role": "assistant", "content": context.question}],
                }
        return {
            "audio": base64.b64encode(wav).decode("ascii"),
            # Exactly one language: forces transcription into it (no autodetect).
            "language": [language.wispr_code],
            "context": wispr_context,
        }

    async def transcribe(
        self, wav: bytes, language: Language, context: SttContext | None = None
    ) -> Transcript:
        body = self.build_request(wav, language, context)
        require_speech_wav(wav)
        start = time.perf_counter()
        response = await http.post(
            self._client,
            self.name,
            f"{self._base_url}/api",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json=body,
        )
        latency_ms = int((time.perf_counter() - start) * 1000)
        data = http.parse(self.name, response, _Response)
        return Transcript(
            text=data.text or "",
            detected_language=data.detected_language,
            provider=self.name,
            latency_ms=latency_ms,
        )

    async def aclose(self) -> None:
        await self._client.aclose()
