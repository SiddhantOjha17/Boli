# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
"""More scenarios against the real stack: tick boxes, uploads, other languages, the audio path,
and what happens at the PDF when answers are awkward."""

from __future__ import annotations

import io
import wave

import numpy as np
import pymupdf
import pytest

from sunke.config.languages import get_registry
from sunke.forms.field_types import FieldType
from sunke.forms.pdfio import PdfError, content_hash
from sunke.forms.schema import FormSchema
from sunke.session import flow
from sunke.session.engine import ConversationEngine, Services
from sunke.session.state import Phase
from sunke.text import detect_script
from tests.helpers import make_wav
from tests.live.scenarios import (
    AADHAAR,
    FORMS,
    HINDI_PDF,
    MOBILE,
    TAMIL_PDF,
    UJJWALA_PDF,
    begin,
    current,
    mini_form,
    phrases,
)

Stack = tuple[ConversationEngine, Services]


def ink_in(pdf: bytes, before: bytes, box: tuple[float, float, float, float], page: int = 0) -> int:
    z = 2.0

    def render(data: bytes) -> np.ndarray:
        d = pymupdf.open(stream=data, filetype="pdf")
        pix = d[page].get_pixmap(dpi=144, alpha=False)
        return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3).astype(int)

    diff = np.abs(render(pdf) - render(before)).sum(axis=2) > 60
    x0, y0, x1, y1 = (int(v * z) for v in box)
    return int(diff[y0 : y1 + 2, x0 : x1 + 2].sum())


# ---- tick boxes ----------------------------------------------------------------------------


@pytest.mark.live
@pytest.mark.parametrize(
    ("language", "migrant_answer", "caste_answer", "migrant", "caste"),
    [
        ("en", "no", "SC", "No", "SC"),
        ("en", "yes I am a migrant", "others", "Yes", "Others"),
        ("hi", "नहीं", "अनुसूचित जनजाति", "No", "ST"),
    ],
)
async def test_tick_box_answers_pick_the_right_option_and_tick_it(
    stack: Stack, language: str, migrant_answer: str, caste_answer: str, migrant: str, caste: str
) -> None:
    engine, services = stack
    form_id = await mini_form(services, UJJWALA_PDF, ["Migrant", "Caste"])
    session, _ = await begin(engine, services, language, form_id)

    r = await engine.say(session.id, migrant_answer)
    assert r.phase is Phase.COLLECTING  # saved without a yes/no round, next question
    r = await engine.say(session.id, caste_answer)
    assert r.phase is Phase.READBACK

    state = services.store.get(session.id)
    assert {a.value for a in state.answers.values()} == {migrant, caste}

    done = await engine.say(
        session.id, "yes everything is correct" if language == "en" else "सब सही है"
    )
    assert done.phase is Phase.DONE
    assert done.pdf is not None
    schema = state.form
    assert schema is not None
    blank = UJJWALA_PDF.read_bytes()
    for field in schema.fields:
        chosen = next(o for o in field.options if o.label in (migrant, caste))
        others = [o for o in field.options if o is not chosen and o.bbox]
        assert chosen.bbox is not None
        box = (chosen.bbox.x0, chosen.bbox.y0, chosen.bbox.x1, chosen.bbox.y1)
        assert ink_in(done.pdf, blank, box) > 8, (field.label, chosen.label)
        for other in others:
            assert other.bbox is not None
            obox = (other.bbox.x0, other.bbox.y0, other.bbox.x1, other.bbox.y1)
            assert ink_in(done.pdf, blank, obox) == 0, (field.label, other.label)


# ---- uploads -------------------------------------------------------------------------------


@pytest.mark.live
async def test_uploading_a_fillable_pdf_reads_its_fields_directly(stack: Stack) -> None:
    engine, services = stack
    session, _ = await engine.start("en")
    data = (FORMS / "derived" / "ujjwala_kyc_v5_en.fillable.pdf").read_bytes()
    reply = await engine.upload_form(session.id, data)
    state = services.store.get(session.id)
    assert state.form is not None
    assert state.form.source == "acroform"
    assert reply.phase is Phase.COLLECTING
    labels = [f.label for f in flow.fillable(state)]
    assert "First Name" in labels
    assert not any("signature" in label.lower() for label in labels)  # skipped, not asked


@pytest.mark.live
async def test_uploading_a_photo_of_a_form_works_end_to_end_to_the_first_question(
    stack: Stack,
) -> None:
    import cv2

    from tests.integration.test_photo import encode, page_image, photograph

    engine, services = stack
    session, _ = await engine.start("en")
    photo = encode(photograph(page_image()))  # the Hindi form, "photographed" with perspective
    reply = await engine.upload_form(session.id, photo)
    state = services.store.get(session.id)
    assert state.form is not None
    assert state.form.source == "vision"
    assert len(flow.fillable(state)) >= 12
    assert reply.phase is Phase.COLLECTING
    assert reply.field_id is not None
    # the picture of the form works for a photographed form too
    png = await engine.field_view(session.id, reply.field_id)
    assert png[:4] == b"\x89PNG"
    assert cv2 is not None


@pytest.mark.live
async def test_garbage_uploads_are_rejected_cleanly(stack: Stack) -> None:
    engine, _ = stack
    session, _reply = await engine.start("en")
    with pytest.raises(PdfError):
        await engine.upload_form(session.id, b"this is not a form")
    with pytest.raises(PdfError):
        await engine.upload_form(session.id, b"%PDF-1.4 truncated nonsense")
    # the session survives a bad upload
    again = await engine.say(session.id, "I need a gas connection")
    assert again.lines


# ---- every language ------------------------------------------------------------------------


@pytest.mark.live
@pytest.mark.parametrize("language_id", [lang.id for lang in get_registry().speakable()])
async def test_every_language_has_valid_phrases_and_speaks_its_greeting(
    stack: Stack, language_id: str
) -> None:
    engine, services = stack
    language = services.registry.get(language_id)
    p = await phrases(services, language_id)  # the validator guarantees the placeholders
    session, reply = await engine.start(language_id)
    assert reply.audio, "the greeting should be spoken"
    assert reply.audio[0][:4] == b"RIFF"
    greeting_script = detect_script(reply.lines[0])
    if language_id != "en":
        assert greeting_script == language.script, (language_id, reply.lines[0])
    assert "{value}" in p.confirm_value
    engine.wipe(session.id)


@pytest.mark.live
async def test_a_bengali_speaker_fills_a_hindi_form_with_names_in_devanagari(
    stack: Stack,
) -> None:
    engine, services = stack
    form_id = await mini_form(services, HINDI_PDF, ["पूरा नाम", "पेशा"])
    session, _ = await begin(engine, services, "bn", form_id)

    r = await engine.say(session.id, "আমার নাম রাম কুমার")
    assert r.phase is Phase.CONFIRMING
    assert "রাম কুমার" in r.text  # confirmed back in Bengali
    await engine.say(session.id, "হ্যাঁ")
    await engine.say(session.id, "কৃষক")
    r = await engine.say(session.id, "হ্যাঁ")
    assert r.phase is Phase.READBACK
    assert all(detect_script(i.label) == "BENGALI" for i in r.items)  # read back in Bengali

    done = await engine.say(session.id, "সব ঠিক আছে")
    assert done.phase is Phase.DONE
    assert done.pdf is not None
    out = pymupdf.open(stream=done.pdf, filetype="pdf")
    state_form = services.store  # wiped; read the schema from the library instead
    assert state_form is not None
    library = await services.forms.get(content_hash(HINDI_PDF.read_bytes()))
    assert library is not None
    name_box = library.fields[0].bbox
    assert name_box is not None
    clip = pymupdf.Rect(name_box.x0, name_box.y0, name_box.x1, name_box.y1)
    written: str = out[0].get_text("text", clip=clip)  # type: ignore[assignment]
    assert detect_script(written) == "DEVANAGARI", written


@pytest.mark.live
async def test_an_english_name_on_a_tamil_form_is_flagged_for_a_check_when_unsure(
    stack: Stack,
) -> None:
    """Sarvam turns 'Siddhant' into the Tamil word for 'theory'; the check must catch it."""
    engine, services = stack
    form_id = content_hash(TAMIL_PDF.read_bytes())
    full = await services.forms.get(form_id)
    assert full is not None
    # The Tamil form's blanks are all text/number (no printed name box), so treat its first blank
    # as a name: what is tested is that a doubtful conversion is flagged, whatever the field.
    first_blank = full.fillable_fields()[0].model_copy(update={"type": FieldType.NAME})
    await services.forms.put(full.model_copy(update={"fields": (first_blank,)}))
    session, _ = await begin(engine, services, "en", form_id)
    await engine.say(session.id, "Siddhant Ojha")
    await engine.say(session.id, "yes")
    done = await engine.say(session.id, "yes that is all correct")
    assert done.phase is Phase.DONE
    assert done.pdf is not None
    assert done.attention, "a doubtful transliteration must be flagged for the person to check"


# ---- the audio path ------------------------------------------------------------------------


@pytest.mark.live
async def test_silence_and_noise_are_handled_without_losing_the_place(stack: Stack) -> None:
    engine, services = stack
    form_id = await mini_form(services, HINDI_PDF, ["पूरा नाम"])
    session, first = await begin(engine, services, "hi", form_id)
    p = await phrases(services, "hi")

    silence = make_wav(1.5, frequency=0.0)
    r = await engine.hear(session.id, silence)
    assert r.lines == [p.not_understood]
    assert r.field_id == first.field_id

    rng = np.random.default_rng(1)
    noise = (rng.normal(0, 3000, 16_000).astype(np.int16)).tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16_000)
        w.writeframes(noise)
    r = await engine.hear(session.id, buf.getvalue())
    assert r.lines, "noise must still get a reply"
    assert r.phase in (Phase.COLLECTING, Phase.CONFIRMING)


@pytest.mark.live
async def test_a_spoken_name_through_the_real_speech_path(stack: Stack) -> None:
    engine, services = stack
    form_id = await mini_form(services, HINDI_PDF, ["पूरा नाम", "टेलीफोन"])
    session, _ = await begin(engine, services, "hi", form_id)
    assert services.tts is not None
    hindi = services.registry.get("hi")

    async def speak(text: str) -> bytes:
        assert services.tts is not None
        return (await services.tts.synthesize(text, hindi, sample_rate=16_000)).wav

    r = await engine.hear(session.id, await speak("मेरा नाम सुनीता देवी है"))
    assert r.phase is Phase.CONFIRMING
    assert r.heard
    assert "सुनीता" in r.text
    r = await engine.hear(session.id, await speak("हाँ"))
    assert r.phase is Phase.COLLECTING

    r = await engine.hear(session.id, await speak("नौ आठ सात छह पाँच चार तीन दो एक शून्य"))
    assert r.phase is Phase.CONFIRMING
    assert MOBILE[:4] in r.text.replace(" ", "")
    r = await engine.hear(session.id, await speak("हाँ"))
    assert r.phase is Phase.READBACK


# ---- awkward answers at the PDF ------------------------------------------------------------


@pytest.mark.live
async def test_an_answer_too_long_for_its_box_is_flagged_not_silently_cut(stack: Stack) -> None:
    engine, services = stack
    form_id = await mini_form(services, HINDI_PDF, ["पेशा"])
    session, _ = await begin(engine, services, "hi", form_id)
    long_answer = (
        "मैं पिछले बीस वर्षों से अपने परिवार की पाँच बीघा ज़मीन पर गेहूँ धान और सरसों की खेती करता हूँ, "
        "इसके अलावा गाँव के बाज़ार में किराने की एक छोटी दुकान भी चलाता हूँ, और सर्दियों में पास की "
        "चीनी मिल में मौसमी मज़दूरी भी करता हूँ ताकि बच्चों की पढ़ाई का खर्च निकल सके और घर चल सके"
    )
    r = await engine.say(session.id, long_answer)
    assert r.phase is Phase.CONFIRMING
    await engine.say(session.id, "हाँ")
    done = await engine.say(session.id, "सब सही है")
    assert done.phase is Phase.DONE
    assert done.attention, "text that cannot fit must be flagged"


@pytest.mark.live
async def test_a_complete_ujjwala_style_form_in_english_with_every_kind_of_answer(
    stack: Stack,
) -> None:
    engine, services = stack
    form_id = await mini_form(
        services, UJJWALA_PDF, ["First Name", "Last Name", "Aadhaar", "Mobile", "Date of Birth"]
    )
    session, _ = await begin(engine, services, "en", form_id)
    for said in ("Ram", "Kumar", AADHAAR, MOBILE, "fifteenth of March 1980"):
        r = await engine.say(session.id, said)
        if r.phase is Phase.CONFIRMING:
            r = await engine.say(session.id, "yes")
    state = services.store.get(session.id)
    assert state.phase is Phase.READBACK, state.phase
    done = await engine.say(session.id, "everything is correct")
    assert done.phase is Phase.DONE
    assert done.pdf is not None
    assert done.attention == []
    _ = FormSchema  # imported for type context
    _ = current
