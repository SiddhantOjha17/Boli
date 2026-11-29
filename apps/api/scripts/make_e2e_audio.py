"""Generate the spoken clips the browser tests play into the fake microphone.

Usage (from apps/api):  uv run python scripts/make_e2e_audio.py

Real Sarvam TTS at 16 kHz, plus 2 s of trailing silence so the app's end-of-speech detector
fires. Written to fixtures/audio/generated/e2e/ (git-ignored).
"""

from __future__ import annotations

import asyncio
import io
import wave
from pathlib import Path

from sunke.adapters.tts.sarvam import SarvamTTS
from sunke.config.languages import get_registry
from sunke.config.settings import REPO_ROOT, get_settings

OUT = REPO_ROOT / "fixtures" / "audio" / "generated" / "e2e"
CLIPS = {"need-hi": ("hi", "मुझे बैंक में खाता खुलवाना है")}


def with_silence(wav: bytes, seconds: float) -> bytes:
    with wave.open(io.BytesIO(wav), "rb") as src:
        params = src.getparams()
        frames = src.readframes(src.getnframes())
    silence = bytes(int(params.framerate * seconds) * params.sampwidth * params.nchannels)
    out = io.BytesIO()
    with wave.open(out, "wb") as dst:
        dst.setparams(params)
        dst.writeframes(frames + silence)
    return out.getvalue()


async def main() -> None:
    settings = get_settings()
    tts = SarvamTTS(settings.require("sarvam_api_key"), settings.sarvam_base_url)
    try:
        await asyncio.to_thread(OUT.mkdir, parents=True, exist_ok=True)
        for name, (language_id, text) in CLIPS.items():
            speech = await tts.synthesize(text, get_registry().get(language_id), sample_rate=16_000)
            path = OUT / f"{name}.wav"
            await asyncio.to_thread(Path.write_bytes, path, with_silence(speech.wav, 2.0))
            print(f"wrote {path}")
    finally:
        await tts.aclose()


if __name__ == "__main__":
    asyncio.run(main())
