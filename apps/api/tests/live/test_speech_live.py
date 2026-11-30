"""Real Sarvam text-to-speech. Run with `make test-live` (spends a little Sarvam credit)."""

from __future__ import annotations

import io
import wave

import pytest

from boli.adapters.tts.sarvam import SarvamTTS
from boli.config.languages import get_registry


def wav_facts(data: bytes) -> tuple[int, int, int, float]:
    with wave.open(io.BytesIO(data), "rb") as w:
        return (
            w.getframerate(),
            w.getnchannels(),
            w.getsampwidth(),
            w.getnframes() / w.getframerate(),
        )


@pytest.mark.live
@pytest.mark.parametrize("language_id", ["hi", "en", "ta"])
async def test_tts_returns_a_playable_wav_at_the_requested_rate(
    sarvam_tts: SarvamTTS, language_id: str
) -> None:
    speech = await sarvam_tts.synthesize(
        "नमस्ते" if language_id == "hi" else "Hello",
        get_registry().get(language_id),
        sample_rate=22_050,
    )
    rate, channels, width, seconds = wav_facts(speech.wav)
    assert rate == 22_050
    assert channels == 1
    assert width == 2
    assert seconds > 0.3
    assert speech.latency_ms > 0
