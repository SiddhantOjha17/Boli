"""Value preparation paths that need no translation service (same language, codes, dates)."""

import pytest

from sunke.adapters.text.sarvam import SarvamText
from sunke.config.languages import Language, get_registry
from sunke.forms.field_types import FieldType
from sunke.forms.schema import BBox, FormField
from sunke.pdf.prepare import PreparedFill, format_date, prepare_fill

REG = get_registry()
HI, EN = REG.get("hi"), REG.get("en")
# An unreachable service: any test that needs a real conversion would fail loudly, which proves
# these paths never call one.
OFFLINE = SarvamText("unused", "http://127.0.0.1:9")


def make_field(ftype: FieldType, comb: int | None = None) -> FormField:
    return FormField(
        id="f",
        label="x",
        type=ftype,
        page=0,
        bbox=BBox(x0=0, y0=0, x1=100, y1=10),
        comb=comb,
    )


async def prep(
    ftype: FieldType,
    answer: str,
    comb: int | None = None,
    user: Language = HI,
    form: Language = EN,
) -> PreparedFill:
    return await prepare_fill(
        make_field(ftype, comb),
        answer,
        user=user,
        form=form,
        english=EN,
        transliterator=OFFLINE,
        translator=OFFLINE,
    )


def test_date_formats() -> None:
    assert format_date("1980-03-15", 8) == "15031980"
    assert format_date("1980-03-15", None) == "15/03/1980"
    assert format_date("1980-03-05", 10) == "05/03/1980"


async def test_dates_and_codes_never_need_a_conversion_service() -> None:
    d = await prep(FieldType.DATE, "1980-03-15", comb=8)
    assert d.fill.text == "15031980"
    assert not d.converted
    assert (await prep(FieldType.AADHAAR, "234567890124")).fill.text == "234567890124"
    assert (await prep(FieldType.MOBILE, "९८७६५४३२१०")).fill.text == "9876543210"
    assert (await prep(FieldType.PAN, "abcpe1234f")).fill.text == "ABCPE1234F"
    assert (await prep(FieldType.IFSC, "sbin0001234")).fill.text == "SBIN0001234"


async def test_choices_and_checkboxes_pass_through() -> None:
    radio = await prep(FieldType.RADIO, "Female")
    assert radio.fill.choice == "Female"
    assert (await prep(FieldType.CHECKBOX, "yes")).fill.checked is True
    assert (await prep(FieldType.CHECKBOX, "no")).fill.checked is False


async def test_a_name_already_in_the_forms_language_is_written_as_is() -> None:
    same = await prep(FieldType.NAME, "राम कुमार", user=HI, form=HI)
    assert same.fill.text == "राम कुमार"
    assert not same.converted
    already_latin = await prep(FieldType.NAME, "Ram Kumar", user=HI, form=EN)
    assert already_latin.fill.text == "Ram Kumar"
    assert not already_latin.converted


async def test_latin_names_in_boxes_are_written_in_capitals() -> None:
    boxed = await prep(FieldType.NAME, "Ram Kumar", comb=22, user=HI, form=EN)
    assert boxed.fill.text == "RAM KUMAR"
    unboxed = await prep(FieldType.NAME, "Ram Kumar", user=HI, form=EN)
    assert unboxed.fill.text == "Ram Kumar"


async def test_a_real_conversion_is_attempted_when_languages_differ() -> None:
    from sunke.adapters.errors import ProviderError

    with pytest.raises(ProviderError):  # the offline service is unreachable
        await prep(FieldType.NAME, "राम कुमार", user=HI, form=EN)
