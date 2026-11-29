"""Pick the speech-to-text implementation from settings."""

from __future__ import annotations

import httpx

from sunke.adapters.stt.base import SpeechToText
from sunke.adapters.stt.sarvam import SarvamSTT
from sunke.adapters.stt.wispr import WisprSTT
from sunke.config.settings import Settings


def make_stt(settings: Settings, client: httpx.AsyncClient | None = None) -> SpeechToText:
    if settings.stt_provider == "wispr":
        return WisprSTT(settings.require("wispr_api_key"), settings.wispr_base_url, client)
    return SarvamSTT(settings.require("sarvam_api_key"), settings.sarvam_base_url, client)
