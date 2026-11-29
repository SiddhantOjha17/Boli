"""Sarvam Saaras speech-to-text."""

from __future__ import annotations

import json
import time

import httpx
from pydantic import BaseModel

from sunke.adapters import http
from sunke.adapters.errors import UnsupportedLanguageError
from sunke.adapters.stt.base import SttContext, Transcript
from sunke.audio import require_speech_wav
from sunke.config.languages import Language

MODEL = "saaras:v4"
MAX_KEYTERM_CHARS = 64


class _Response(BaseModel):
    transcript: str | None = None
    language_code: str | None = None


class SarvamSTT:
    name = "sarvam"

    def __init__(self, api_key: str, base_url: str, client: httpx.AsyncClient | None = None):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client or http.make_client()

    async def transcribe(
        self, wav: bytes, language: Language, context: SttContext | None = None
    ) -> Transcript:
        if not language.stt_sarvam:
            raise UnsupportedLanguageError(self.name, language.id)
        require_speech_wav(wav)

        data: dict[str, str] = {
            "model": MODEL,
            "mode": "transcribe",
            "language_code": language.sarvam_code,
        }
        if context and context.hints:
            keyterms = [h for h in context.hints if 0 < len(h) <= MAX_KEYTERM_CHARS]
            if keyterms:
                data["keyterms"] = json.dumps(keyterms, ensure_ascii=False)

        start = time.perf_counter()
        response = await http.post(
            self._client,
            self.name,
            f"{self._base_url}/speech-to-text",
            headers={"api-subscription-key": self._api_key},
            files={"file": ("answer.wav", wav, "audio/wav")},
            data=data,
        )
        latency_ms = int((time.perf_counter() - start) * 1000)
        body = http.parse(self.name, response, _Response)
        return Transcript(
            text=body.transcript or "",
            detected_language=body.language_code,
            provider=self.name,
            latency_ms=latency_ms,
        )

    async def aclose(self) -> None:
        await self._client.aclose()
