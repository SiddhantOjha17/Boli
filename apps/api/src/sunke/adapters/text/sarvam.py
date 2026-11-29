"""Sarvam translation (sarvam-translate) and transliteration."""

from __future__ import annotations

import httpx
from pydantic import BaseModel

from sunke.adapters import http
from sunke.config.languages import Language
from sunke.text import detect_script

TRANSLATE_MODEL = "sarvam-translate:v1"


class _TranslateResponse(BaseModel):
    translated_text: str


class _TransliterateResponse(BaseModel):
    transliterated_text: str


class SarvamText:
    """Implements both `Translator` and `Transliterator` with one HTTP client."""

    name = "sarvam"

    def __init__(self, api_key: str, base_url: str, client: httpx.AsyncClient | None = None):
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client or http.make_client()

    async def translate(self, text: str, source: Language, target: Language) -> str:
        if not text.strip() or source.id == target.id:
            return text
        response = await http.post(
            self._client,
            self.name,
            f"{self._base_url}/translate",
            headers={"api-subscription-key": self._api_key},
            json={
                "input": text,
                "source_language_code": source.sarvam_code,
                "target_language_code": target.sarvam_code,
                "model": TRANSLATE_MODEL,
            },
        )
        return http.parse(self.name, response, _TranslateResponse).translated_text

    async def transliterate(self, text: str, source: Language, target: Language) -> str:
        """Write `text` in `target`'s script. Text already in that script is returned unchanged,
        so a name the user typed or spoke in the form's own language is never mangled."""
        if not text.strip() or detect_script(text) == target.script:
            return text
        if source.id != "en" and target.id != "en":
            # Sarvam only transliterates to or from English ("We do not support Indic-Indic
            # transliteration"), so go through English: Hindi -> English -> Tamil.
            english = self._english()
            via = await self.transliterate(text, source, english)
            return await self.transliterate(via, english, target)
        response = await http.post(
            self._client,
            self.name,
            f"{self._base_url}/transliterate",
            headers={"api-subscription-key": self._api_key},
            json={
                "input": text,
                "source_language_code": source.sarvam_code,
                "target_language_code": target.sarvam_code,
            },
        )
        return http.parse(self.name, response, _TransliterateResponse).transliterated_text

    @staticmethod
    def _english() -> Language:
        from sunke.config.languages import get_registry

        return get_registry().get("en")

    async def aclose(self) -> None:
        await self._client.aclose()
