"""Real Sarvam (and, when the key exists, Wispr) speech calls. Run with `make test-live`."""

from __future__ import annotations

import pytest

from sunke.adapters.stt.base import SttContext
from sunke.adapters.stt.sarvam import SarvamSTT
from sunke.adapters.stt.wispr import WisprSTT
from sunke.adapters.tts.sarvam import SarvamTTS
from sunke.audio import SAMPLE_RATE, require_speech_wav
from sunke.config.languages import get_registry
from sunke.evaluation.answers import ALL_KINDS, load_answers
from sunke.evaluation.matrix import get_clip, run_matrix

LAUNCH_LANGUAGES = ("hi", "ta", "bn", "en")


@pytest.mark.live
async def test_tts_returns_valid_16k_speech_wav(sarvam_tts: SarvamTTS) -> None:
    speech = await sarvam_tts.synthesize(
        "आपका नाम क्या है?", get_registry().get("hi"), sample_rate=SAMPLE_RATE
    )
    info = require_speech_wav(speech.wav)
    assert info.seconds > 0.5
    assert speech.latency_ms > 0


@pytest.mark.live
async def test_launch_languages_round_trip_through_tts_and_stt(
    sarvam_stt: SarvamSTT, sarvam_tts: SarvamTTS
) -> None:
    """Numbers, dates and yes/no must be exact; names and villages near-exact.

    Caveat: this is Sarvam TTS audio through Sarvam STT, so it is an optimistic bound.
    """
    registry = get_registry()
    cells = await run_matrix(
        sarvam_stt, sarvam_tts, load_answers(), [registry.get(i) for i in LAUNCH_LANGUAGES]
    )
    failures: list[str] = []
    for cell in cells:
        assert cell.score is not None, f"{cell.language_id}/{cell.kind}: {cell.note}"
        needed = 0.75 if cell.kind in ("name", "village") else 1.0
        if cell.score < needed:
            failures.append(
                f"{cell.language_id}/{cell.kind}: score {cell.score:.2f} < {needed} "
                f"(said {cell.said!r}, got {cell.transcript!r})"
            )
    assert not failures, "\n".join(failures)


@pytest.mark.live
async def test_hints_are_accepted_as_keyterms(sarvam_stt: SarvamSTT, sarvam_tts: SarvamTTS) -> None:
    hindi = get_registry().get("hi")
    answers = load_answers()
    wav = await get_clip(sarvam_tts, hindi, "village", answers.text_for("hi", "village"))
    transcript = await sarvam_stt.transcribe(
        wav, hindi, SttContext(question="आपका गाँव कौन सा है?", hints=("रामपुर",))
    )
    assert not transcript.is_empty
    assert transcript.provider == "sarvam"


@pytest.mark.live
@pytest.mark.parametrize("kind", ALL_KINDS)
async def test_every_answer_kind_is_transcribed_for_hindi(
    sarvam_stt: SarvamSTT, sarvam_tts: SarvamTTS, kind: str
) -> None:
    hindi = get_registry().get("hi")
    answers = load_answers()
    wav = await get_clip(sarvam_tts, hindi, kind, answers.text_for("hi", kind))  # pyright: ignore[reportArgumentType]
    transcript = await sarvam_stt.transcribe(wav, hindi)
    assert not transcript.is_empty


@pytest.mark.wispr
async def test_wispr_transcribes_a_hindi_clip(wispr_stt: WisprSTT, sarvam_tts: SarvamTTS) -> None:
    """Contract test for the Wispr adapter. Skipped until WISPR_API_KEY is set (milestone M8)."""
    hindi = get_registry().get("hi")
    wav = await get_clip(sarvam_tts, hindi, "name", load_answers().text_for("hi", "name"))
    transcript = await wispr_stt.transcribe(
        wav, hindi, SttContext(question="आपका नाम क्या है?", hints=("राम कुमार",))
    )
    assert transcript.provider == "wispr"
    assert not transcript.is_empty
