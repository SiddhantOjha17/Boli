"""Audio helpers. Pure Python (stdlib `wave`), no ffmpeg.

The whole system standardises on 16 kHz mono 16-bit PCM WAV, which is what Wispr requires and
what Sarvam works best with. The browser produces it (see apps/web), so the backend only
validates it.
"""

from __future__ import annotations

import io
import wave
from dataclasses import dataclass

from sunke.adapters.errors import AudioFormatError

SAMPLE_RATE = 16_000
SAMPLE_WIDTH_BYTES = 2
CHANNELS = 1
# Wispr limit is 6 minutes; Sarvam REST is for clips under 30 s. A form answer is seconds long.
MAX_SECONDS = 30.0


@dataclass(frozen=True)
class WavInfo:
    sample_rate: int
    channels: int
    sample_width: int
    frames: int

    @property
    def seconds(self) -> float:
        return self.frames / self.sample_rate


def read_wav_info(data: bytes) -> WavInfo:
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            return WavInfo(
                wav.getframerate(), wav.getnchannels(), wav.getsampwidth(), wav.getnframes()
            )
    except (wave.Error, EOFError) as exc:
        raise AudioFormatError(f"not a readable WAV file: {exc}") from exc


def require_speech_wav(data: bytes) -> WavInfo:
    """Validate that audio is 16 kHz mono 16-bit PCM WAV within the length limit."""
    info = read_wav_info(data)
    if info.sample_rate != SAMPLE_RATE:
        raise AudioFormatError(f"sample rate must be {SAMPLE_RATE} Hz, got {info.sample_rate}")
    if info.channels != CHANNELS:
        raise AudioFormatError(f"audio must be mono, got {info.channels} channels")
    if info.sample_width != SAMPLE_WIDTH_BYTES:
        raise AudioFormatError(f"audio must be 16-bit, got {info.sample_width * 8}-bit")
    if info.frames == 0:
        raise AudioFormatError("audio is empty")
    if info.seconds > MAX_SECONDS:
        raise AudioFormatError(f"audio is {info.seconds:.1f}s; limit is {MAX_SECONDS:.0f}s")
    return info
