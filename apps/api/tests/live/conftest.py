"""Fixtures for the live suite: real clients, real keys from .env.

If a key is missing the test is skipped with a clear reason (not failed, not faked).
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from sunke.adapters.llm.claude import ClaudeLLM
from sunke.adapters.stt.sarvam import SarvamSTT
from sunke.adapters.stt.wispr import WisprSTT
from sunke.adapters.text.sarvam import SarvamText
from sunke.adapters.tts.sarvam import SarvamTTS
from sunke.config.settings import MissingSettingError, Settings, get_settings


def _require(settings: Settings, name: str) -> str:
    try:
        return settings.require(name)  # pyright: ignore[reportArgumentType]
    except MissingSettingError as exc:
        pytest.skip(str(exc))


@pytest.fixture
async def sarvam_stt() -> AsyncIterator[SarvamSTT]:
    settings = get_settings()
    stt = SarvamSTT(_require(settings, "sarvam_api_key"), settings.sarvam_base_url)
    yield stt
    await stt.aclose()


@pytest.fixture
async def sarvam_tts() -> AsyncIterator[SarvamTTS]:
    settings = get_settings()
    tts = SarvamTTS(_require(settings, "sarvam_api_key"), settings.sarvam_base_url)
    yield tts
    await tts.aclose()


@pytest.fixture
async def wispr_stt() -> AsyncIterator[WisprSTT]:
    settings = get_settings()
    stt = WisprSTT(_require(settings, "wispr_api_key"), settings.wispr_base_url)
    yield stt
    await stt.aclose()


@pytest.fixture
async def sarvam_text() -> AsyncIterator[SarvamText]:
    settings = get_settings()
    text = SarvamText(_require(settings, "sarvam_api_key"), settings.sarvam_base_url)
    yield text
    await text.aclose()


@pytest.fixture
def claude() -> ClaudeLLM:
    return ClaudeLLM(_require(get_settings(), "anthropic_api_key"))
