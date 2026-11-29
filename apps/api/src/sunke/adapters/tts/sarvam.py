"""Sarvam Bulbul text-to-speech."""

from __future__ import annotations

import base64
import time

import httpx
from pydantic import BaseModel

from sunke.adapters import http
from sunke.adapters.errors import ProviderError, UnsupportedLanguageError
from sunke.adapters.tts.base import Speech
from sunke.config.languages import Language

MAX_CHARS = 2_500
SUPPORTED_SAMPLE_RATES = frozenset({8000, 16000, 22050, 24000, 32000, 44100, 48000})


class _Response(BaseModel):
    audios: list[str] = []


class SarvamTTS:
    name = "sarvam"

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str = "bulbul:v3",
        client: httpx.AsyncClient | None = None,
    ):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._client = client or http.make_client()

    async def synthesize(
        self, text: str, language: Language, *, sample_rate: int = 22_050
    ) -> Speech:
        if not language.tts:
            raise UnsupportedLanguageError(self.name, language.id)
        if not text.strip():
            raise ValueError("cannot synthesize empty text")
        if len(text) > MAX_CHARS:
            raise ValueError(f"text is {len(text)} characters; limit is {MAX_CHARS}")
        if sample_rate not in SUPPORTED_SAMPLE_RATES:
            raise ValueError(f"unsupported sample rate {sample_rate}")

        start = time.perf_counter()
        response = await http.post(
            self._client,
            self.name,
            f"{self._base_url}/text-to-speech",
            headers={"api-subscription-key": self._api_key},
            json={
                "text": text,
                "language_code": language.sarvam_code,
                "model": self._model,
                "speech_sample_rate": sample_rate,
            },
        )
        latency_ms = int((time.perf_counter() - start) * 1000)
        audios = http.parse(self.name, response, _Response).audios
        if not audios:
            raise ProviderError(self.name, "response contained no audio")
        return Speech(
            wav=base64.b64decode(audios[0]),
            sample_rate=sample_rate,
            provider=self.name,
            latency_ms=latency_ms,
            characters=len(text),
        )

    async def aclose(self) -> None:
        await self._client.aclose()
