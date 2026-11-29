"""Cross-language value preparation with the real Sarvam services (the demo-B path)."""

from __future__ import annotations

import pytest

from sunke.adapters.text.sarvam import SarvamText
from sunke.config.languages import get_registry
from sunke.forms.field_types import FieldType
from sunke.forms.schema import BBox, FormField
from sunke.pdf.prepare import prepare_fill
from sunke.text import detect_script, normalize

REG = get_registry()


def field(ftype: FieldType, comb: int | None = None) -> FormField:
    return FormField(
        id="f", label="x", type=ftype, page=0, bbox=BBox(x0=0, y0=0, x1=100, y1=10), comb=comb
    )


@pytest.mark.live
async def test_tamil_speakers_name_is_written_in_capitals_into_an_english_boxed_field(
    sarvam_text: SarvamText,
) -> None:
    prepared = await prepare_fill(
        field(FieldType.NAME, comb=22),
        "ராம்",
        user=REG.get("ta"),
        form=REG.get("en"),
        english=REG.get("en"),
        transliterator=sarvam_text,
        translator=sarvam_text,
    )
    assert prepared.converted
    assert prepared.confident
    assert prepared.fill.text == "RAM"


@pytest.mark.live
async def test_free_text_is_translated_into_the_forms_language(sarvam_text: SarvamText) -> None:
    prepared = await prepare_fill(
        field(FieldType.TEXT),
        "किसान",
        user=REG.get("hi"),
        form=REG.get("en"),
        english=REG.get("en"),
        transliterator=sarvam_text,
        translator=sarvam_text,
    )
    assert prepared.converted
    assert detect_script(prepared.text) == "LATIN"
    assert "farmer" in normalize(prepared.text)


@pytest.mark.live
async def test_english_speaker_filling_a_hindi_form_gets_devanagari(
    sarvam_text: SarvamText,
) -> None:
    prepared = await prepare_fill(
        field(FieldType.NAME),
        "Ram Kumar",
        user=REG.get("en"),
        form=REG.get("hi"),
        english=REG.get("en"),
        transliterator=sarvam_text,
        translator=sarvam_text,
    )
    assert prepared.converted
    assert detect_script(prepared.text) == "DEVANAGARI"
