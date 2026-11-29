import pytest

from sunke.adapters.errors import AudioFormatError
from sunke.audio import MAX_SECONDS, read_wav_info, require_speech_wav
from tests.helpers import make_wav


def test_valid_speech_wav_is_accepted() -> None:
    info = require_speech_wav(make_wav(1.0))
    assert info.sample_rate == 16_000
    assert info.seconds == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"rate": 44_100}, "sample rate"),
        ({"channels": 2}, "mono"),
        ({"width": 1}, "16-bit"),
    ],
)
def test_wrong_format_is_rejected_with_a_specific_reason(
    kwargs: dict[str, int], message: str
) -> None:
    with pytest.raises(AudioFormatError, match=message):
        require_speech_wav(make_wav(0.2, **kwargs))


def test_empty_audio_is_rejected() -> None:
    with pytest.raises(AudioFormatError, match="empty"):
        require_speech_wav(make_wav(0.0))


def test_too_long_audio_is_rejected() -> None:
    with pytest.raises(AudioFormatError, match="limit"):
        require_speech_wav(make_wav(MAX_SECONDS + 1))


def test_non_wav_bytes_are_rejected() -> None:
    with pytest.raises(AudioFormatError, match="not a readable WAV"):
        read_wav_info(b"this is definitely not audio")
