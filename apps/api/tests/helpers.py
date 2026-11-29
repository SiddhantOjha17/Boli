"""Shared test helpers. Everything here builds real artifacts; nothing imitates a service."""

from __future__ import annotations

import io
import math
import struct
import wave


def make_wav(
    seconds: float = 0.5,
    *,
    rate: int = 16_000,
    channels: int = 1,
    width: int = 2,
    frequency: float = 440.0,
) -> bytes:
    """A real PCM WAV file containing a sine tone."""
    frames = int(seconds * rate)
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(width)
        wav.setframerate(rate)
        if width == 2:
            samples = (
                struct.pack("<h", int(12_000 * math.sin(2 * math.pi * frequency * i / rate)))
                for i in range(frames)
            )
            wav.writeframes(b"".join(s * channels for s in samples))
        else:
            wav.writeframes(bytes(frames * channels * width))
    return out.getvalue()
