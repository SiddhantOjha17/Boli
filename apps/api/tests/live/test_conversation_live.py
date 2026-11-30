# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
"""A whole conversation with the real stack: Pydantic AI agents (Claude Haiku), Sarvam translate
and speech, the vision-extracted Hindi Jan Dhan form, and a real PDF at the end.

The person's side is scripted text (what dictation with the Wispr app would have typed).
Run with `make test-live`.
"""

from __future__ import annotations

import json
import re

import numpy as np
import pymupdf
import pytest

from boli.config.settings import REPO_ROOT
from boli.forms.pdfio import content_hash
from boli.session import flow
from boli.session.engine import ConversationEngine, Reply, Services
from boli.session.state import Phase
from boli.session.store import UnknownSessionError
from boli.validators.identifiers import verhoeff_check_digit
from tests.live.conftest import WireRecorder

FORMS = REPO_ROOT / "fixtures" / "forms"
HINDI_FORM = FORMS / "pmjdy_account_opening_hi.pdf"
HINDI_FORM_ID = content_hash(HINDI_FORM.read_bytes())

AADHAAR = "23456789012" + verhoeff_check_digit("23456789012")
WRONG_AADHAAR = AADHAAR[:-1] + str((int(AADHAAR[-1]) + 1) % 10)
MOBILE = "9876543210"

# What the person says for each field, keyed by the start of the field's printed label.
ANSWERS: dict[str, str] = {
    "शाखा का नाम": "शिवाजी नगर शाखा",
    "गांव": "रामपुर",
    "जिला": "बाराबंकी",
    "राज्य": "उत्तर प्रदेश",
    "पूरा नाम": "मेरा नाम सुनीता देवी है",
    "पिता का नाम": "श्री द्वारका प्रसाद",
    "पता": "ग्राम रामपुर, पोस्ट मसौली, जिला बाराबंकी",
    "पिन कोड": "2 2 5 0 0 1",
    "टेलीफोन": f"मेरा नंबर {MOBILE[:5]} {MOBILE[5:]} है",
    "जन्मतिथि": "15 मार्च 1980",
    "आधार": f"{AADHAAR[:4]} {AADHAAR[4:8]} {AADHAAR[8:]}",
    "पेशा": "किसान",
}
DONT_HAVE = "मेरे पास नहीं है"


def utterance_for(label: str) -> str:
    for start, said in ANSWERS.items():
        if label.startswith(start):
            return said
    return DONT_HAVE


def digits_leaked(text: str) -> list[str]:
    """Any run of 9+ digits (allowing single spaces or dashes inside), which is what an Aadhaar,
    mobile or account number looks like on the wire."""
    return re.findall(r"(?<!\d)\d(?:[ -]?\d){8,}(?!\d)", text)


def wire_text(wire: WireRecorder) -> str:
    """Request bodies with JSON unicode escapes decoded, so Indic text is searchable."""
    out: list[str] = []
    for body in wire.bodies:
        try:
            out.append(json.dumps(json.loads(body), ensure_ascii=False))
        except ValueError:
            out.append(body)
    return "\n".join(out)


async def drive_to_readback(
    engine: ConversationEngine, services: Services, session_id: str, first: Reply
) -> tuple[Reply, list[str]]:
    """Answer whatever is asked until the read-back; returns the reply and the labels asked."""
    reply = first
    asked: list[str] = []
    wrong_aadhaar_sent = False
    for _ in range(120):
        if reply.phase is Phase.READBACK:
            return reply, asked
        session = services.store.get(session_id)
        if reply.phase is Phase.CONFIRMING:
            reply = await engine.say(session_id, "हाँ, सही है")
            continue
        field = flow.current_field(session)
        assert field is not None, reply
        asked.append(field.label)
        if field.label.startswith("आधार") and not wrong_aadhaar_sent:
            wrong_aadhaar_sent = True
            reply = await engine.say(session_id, f"{WRONG_AADHAAR}")
            phrases = await services.agents.phrases(services.registry.get("hi"))
            assert reply.lines[0] == phrases.invalid_bad_checksum, reply.lines
            assert reply.phase is Phase.COLLECTING
            continue
        reply = await engine.say(session_id, utterance_for(field.label))
    pytest.fail(f"never reached the read-back; last reply: {reply.lines}")


@pytest.mark.live
async def test_hindi_speaker_fills_the_hindi_jan_dhan_form_end_to_end(
    stack: tuple[ConversationEngine, Services], wire: WireRecorder
) -> None:
    engine, services = stack
    session, greeting = await engine.start("hi")
    assert greeting.phase is Phase.CHOOSING_FORM
    assert greeting.audio, "the greeting should have been spoken"

    first = await engine.choose_form(session.id, HINDI_FORM_ID)
    assert first.phase is Phase.COLLECTING
    assert first.field_id is not None
    assert first.audio

    readback, asked = await drive_to_readback(engine, services, session.id, first)
    # the form's own serial number is for the bank, not the applicant: never asked
    assert "न." not in asked, asked
    assert any(label.startswith("शाखा") for label in asked)

    # ---- the read-back speaks every answer, in Hindi ---------------------------------------
    text = readback.text
    assert "सुनीता देवी" in text
    assert "द्वारका प्रसाद" in text
    assert f"{AADHAAR[:4]} {AADHAAR[4:8]} {AADHAAR[8:]}" in text
    assert readback.progress[0] == readback.progress[1]

    # ---- change one field by voice, then confirm everything --------------------------------
    changed = await engine.say(session.id, "पिता का नाम बदलना है")
    assert changed.phase is Phase.CORRECTING
    field = flow.current_field(services.store.get(session.id))
    assert field is not None
    assert field.label.startswith("पिता")
    corrected = await engine.say(session.id, "श्री रामलाल वर्मा")
    assert corrected.phase is Phase.CONFIRMING
    again = await engine.say(session.id, "हाँ")
    assert again.phase is Phase.READBACK
    assert "रामलाल वर्मा" in again.text
    assert "द्वारका प्रसाद" not in again.text

    # Many required boxes were left blank on purpose: it warns once, and then lets them finish.
    warned = await engine.say(session.id, "हाँ, सब सही है")
    assert warned.phase is Phase.READBACK
    phrases = await services.agents.phrases(services.registry.get("hi"))
    assert phrases.still_required.split("{items}")[0].strip()[:8] in warned.text
    final = await engine.say(session.id, "नहीं, ऐसे ही ठीक है")
    assert final.phase is Phase.DONE
    assert final.pdf is not None
    assert final.audio

    # ---- the printed PDF has the answers in the right boxes --------------------------------
    blank = pymupdf.open(stream=HINDI_FORM.read_bytes(), filetype="pdf")
    filled = pymupdf.open(stream=final.pdf, filetype="pdf")
    assert filled.page_count == blank.page_count
    before = np.frombuffer(blank[0].get_pixmap(dpi=144, alpha=False).samples, np.uint8)
    after = np.frombuffer(filled[0].get_pixmap(dpi=144, alpha=False).samples, np.uint8)
    assert int((np.abs(before.astype(int) - after.astype(int)) > 60).sum()) > 2000

    # ---- the session is gone; nothing was kept ---------------------------------------------
    with pytest.raises(UnknownSessionError):
        services.store.get(session.id)
    assert len(services.store) == 0

    # ---- privacy: no number-like secret ever went to the language model --------------------
    sent = wire_text(wire)
    assert wire.bodies, "the recorder saw no traffic, so this check proves nothing"
    assert "रामलाल" in sent, "non-sensitive answers do go to the interpreter (sanity check)"
    assert digits_leaked(sent) == []
    assert AADHAAR not in sent
    assert MOBILE not in sent
    assert "1980-03-15" not in sent


UJJWALA = FORMS / "ujjwala_kyc_v5_en.pdf"
UJJWALA_ID = content_hash(UJJWALA.read_bytes())
TAMIL_ANSWERS: dict[str, str] = {
    "First Name": "என் பெயர் ராம்",
    "Last Name": "குமார்",
    "Aadhaar": f"{AADHAAR[:4]} {AADHAAR[4:8]} {AADHAAR[8:]}",
    "Mobile": MOBILE,
    "Date of Birth": "15 மார்ச் 1980",
}


@pytest.mark.live
async def test_tamil_speaker_fills_the_english_ujjwala_form_with_names_in_capitals(
    stack: tuple[ConversationEngine, Services], wire: WireRecorder
) -> None:
    """Demo B: the person speaks Tamil, the form is English. Names are transliterated and written
    one capital letter per box."""
    engine, services = stack
    full = await services.forms.get(UJJWALA_ID)
    assert full is not None
    first_ten = full.fillable_fields()[
        :9
    ]  # keep the conversation short: name rows, ID, mobile, DOB
    await services.forms.put(full.model_copy(update={"fields": first_ten}))

    session, _ = await engine.start("ta")
    reply = await engine.choose_form(session.id, UJJWALA_ID)
    for _ in range(60):
        if reply.phase is Phase.READBACK:
            break
        current = services.store.get(session.id)
        if reply.phase is Phase.CONFIRMING:
            reply = await engine.say(session.id, "ஆம், சரி")
            continue
        field = flow.current_field(current)
        assert field is not None
        said = next((v for k, v in TAMIL_ANSWERS.items() if field.label.startswith(k)), None)
        reply = await engine.say(session.id, said or "என்னிடம் இல்லை")
    assert reply.phase is Phase.READBACK

    final = await engine.say(session.id, "எல்லாம் சரி")
    if final.phase is not Phase.DONE:  # blank required boxes are warned about once
        final = await engine.say(session.id, "இல்லை, இப்படியே இருக்கட்டும்")
    assert final.phase is Phase.DONE
    assert final.pdf is not None

    out = pymupdf.open(stream=final.pdf, filetype="pdf")
    schema = full.model_copy(update={"fields": first_ten})
    written: dict[str, str] = {}
    for field in schema.fields:
        if field.bbox is not None and field.comb:
            rect = pymupdf.Rect(field.bbox.x0, field.bbox.y0, field.bbox.x1, field.bbox.y1)
            page_text: str = out[field.page].get_text("text", clip=rect)  # type: ignore[assignment]
            written[field.label] = "".join(page_text.split())
    assert written["First Name"] == "RAM"
    assert written["Last Name"] == "KUMAR"
    assert written["Aadhaar"] == AADHAAR
    assert written["Mobile"] == MOBILE
    # the boxes also carry the form's printed D D M M Y Y Y Y header, which text extraction sees
    assert written["Date of Birth"].endswith("15031980")
    assert final.attention == []

    sent = wire_text(wire)
    assert digits_leaked(sent) == []
    assert AADHAAR not in sent
