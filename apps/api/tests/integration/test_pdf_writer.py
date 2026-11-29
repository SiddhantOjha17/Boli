# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
"""The PDF writer on real forms: rendered to pixels and checked, not just inspected as objects."""

from __future__ import annotations

import numpy as np
import pymupdf
import pytest
from numpy.typing import NDArray

from sunke.config.settings import REPO_ROOT
from sunke.forms.acroform import parse_acroform
from sunke.forms.schema import BBox, FormSchema
from sunke.pdf.writer import FieldFill, fill_form

FORMS = REPO_ROOT / "fixtures" / "forms"
DPI = 144
Z = DPI / 72


def schema(name: str) -> FormSchema:
    return FormSchema.model_validate_json((FORMS / "schemas" / f"{name}.schema.json").read_text())


def render(pdf: bytes, page: int = 0) -> NDArray[np.uint8]:
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    pix = doc[page].get_pixmap(dpi=DPI, alpha=False)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)


def changed_mask(before: NDArray[np.uint8], after: NDArray[np.uint8]) -> NDArray[np.bool_]:
    return np.abs(before.astype(int) - after.astype(int)).sum(axis=2) > 60


def ink_in(mask: NDArray[np.bool_], box: BBox, pad: float = 0.0) -> int:
    x0, y0 = max(0, int((box.x0 - pad) * Z)), max(0, int((box.y0 - pad) * Z))
    x1, y1 = int((box.x1 + pad) * Z) + 1, int((box.y1 + pad) * Z) + 1
    return int(mask[y0:y1, x0:x1].sum())


def field_by_id(s: FormSchema, field_id: str):
    return next(f for f in s.fields if f.id == field_id)


def test_hindi_text_is_written_inside_its_box_and_nowhere_else() -> None:
    pdf = (FORMS / "pmjdy_account_opening_hi.pdf").read_bytes()
    s = schema("pmjdy_account_opening_hi")
    ids = ["p1-field-4", "p1-field-5", "p1-field-10", "p1-field-13"]
    values = {
        "p1-field-4": FieldFill(text="शिवाजी नगर शाखा"),
        "p1-field-5": FieldFill(text="रामपुर"),
        "p1-field-10": FieldFill(text="श्रीमती सुनीता देवी क्षत्रिय"),
        "p1-field-13": FieldFill(text="ग्राम रामपुर, पोस्ट मसौली, तहसील नवाबगंज, जिला बाराबंकी"),
    }
    result = fill_form(pdf, s, values)
    assert result.warnings == ()

    mask = changed_mask(render(pdf), render(result.pdf))
    boxes = [field_by_id(s, i).bbox for i in ids]
    for box in boxes:
        assert box is not None
        assert ink_in(mask, box, pad=0) > 30, "nothing was written in the box"

    inside = np.zeros_like(mask)
    for box in boxes:
        assert box is not None
        inside[
            int(box.y0 * Z) - 3 : int(box.y1 * Z) + 3, int(box.x0 * Z) - 3 : int(box.x1 * Z) + 3
        ] = True
    assert int((mask & ~inside).sum()) == 0, "ink landed outside the answer boxes"


def test_conjuncts_are_shaped_not_spelled_letter_by_letter() -> None:
    """If shaping failed, क्ष would render as क + virama + ष side by side: wider than one letter
    pair. Shaped, it is a single conjunct glyph no wider than about two plain letters."""
    pdf = (FORMS / "pmjdy_account_opening_hi.pdf").read_bytes()
    s = schema("pmjdy_account_opening_hi")
    box = field_by_id(s, "p1-field-5").bbox
    assert box is not None

    def ink_width(text: str) -> int:
        result = fill_form(pdf, s, {"p1-field-5": FieldFill(text=text)})
        cols = np.where(changed_mask(render(pdf), render(result.pdf)).any(axis=0))[0]
        return int(cols.max() - cols.min())

    conjunct = ink_width("क्ष")
    letters = ink_width("कष")
    assert conjunct <= letters * 1.15, (conjunct, letters)
    spelled_out = ink_width("क्ष्")  # an explicit virama after each: visibly wider
    assert spelled_out > conjunct


@pytest.mark.parametrize(
    "text",
    [
        "ராம் குமார் ஸ்ரீ கிருஷ்ணன்",
        "রাম কুমার ক্ষেত্র",
        "ശ്രീകുമാർ ക്ഷേത്രം",
        "శ్రీనివాస్",
        "ಶ್ರೀನಿವಾಸ",
        "શ્રીમતી",
        "ਸ਼੍ਰੀ ਕੁਮਾਰ",
        "ଶ୍ରୀମତୀ",
        "Ram Kumar 9876543210",
    ],
)
def test_every_script_renders_visible_ink(text: str) -> None:
    pdf = (FORMS / "pmjdy_account_opening_hi.pdf").read_bytes()
    s = schema("pmjdy_account_opening_hi")
    box = field_by_id(s, "p1-field-5").bbox
    assert box is not None
    result = fill_form(pdf, s, {"p1-field-5": FieldFill(text=text)})
    mask = changed_mask(render(pdf), render(result.pdf))
    assert ink_in(mask, box, pad=2) > 40


def test_long_text_is_shrunk_to_fit_and_then_warned_about() -> None:
    pdf = (FORMS / "pmjdy_account_opening_hi.pdf").read_bytes()
    s = schema("pmjdy_account_opening_hi")
    short_box = field_by_id(s, "p1-field-14")  # a one-line 11pt-high cell
    fits = fill_form(pdf, s, {short_box.id: FieldFill(text="ग्राम रामपुर पोस्ट मसौली जिला बाराबंकी")})
    assert fits.warnings == ()
    silly = fill_form(pdf, s, {short_box.id: FieldFill(text="क" * 600)})
    assert [w.kind for w in silly.warnings] == ["text_shrunk_below_minimum"]


def test_comb_fields_put_one_character_in_each_box() -> None:
    pdf = (FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()
    s = schema("ujjwala_kyc_v5_en")
    field = field_by_id(s, "p1-first-name")
    assert field.bbox is not None
    assert field.comb is not None
    result = fill_form(pdf, s, {field.id: FieldFill(text="RAMKUMAR")})
    assert result.warnings == ()
    mask = changed_mask(render(pdf), render(result.pdf))
    cell = field.bbox.width / field.comb
    for i in range(field.comb):
        box = BBox(
            x0=field.bbox.x0 + i * cell + 1,
            y0=field.bbox.y0,
            x1=field.bbox.x0 + (i + 1) * cell - 1,
            y1=field.bbox.y1,
        )
        ink = ink_in(mask, box)
        if i < 8:
            assert ink > 5, f"box {i} is empty"
        else:
            assert ink == 0, f"box {i} should be empty"


def test_comb_overflow_is_reported_and_truncated() -> None:
    pdf = (FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()
    s = schema("ujjwala_kyc_v5_en")
    field = field_by_id(s, "p1-date-of-birth")  # eight boxes: DDMMYYYY
    assert field.comb == 8
    result = fill_form(pdf, s, {field.id: FieldFill(text="9" * (field.comb + 5))})
    assert [w.kind for w in result.warnings] == ["too_long_for_boxes"]


def test_radio_option_gets_a_tick_inside_its_own_box_only() -> None:
    pdf = (FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()
    s = schema("ujjwala_kyc_v5_en")
    migrant = field_by_id(s, "p1-migrant")
    chosen = next(o for o in migrant.options if o.label == "No")
    other = next(o for o in migrant.options if o.label == "Yes")
    assert chosen.bbox is not None
    assert other.bbox is not None
    result = fill_form(pdf, s, {migrant.id: FieldFill(choice="No")})
    mask = changed_mask(render(pdf), render(result.pdf))
    assert ink_in(mask, chosen.bbox, pad=1) > 10
    assert ink_in(mask, other.bbox, pad=1) == 0


def test_unknown_option_is_reported() -> None:
    pdf = (FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()
    s = schema("ujjwala_kyc_v5_en")
    result = fill_form(pdf, s, {"p1-migrant": FieldFill(choice="Maybe")})
    assert [w.kind for w in result.warnings] == ["no_such_option"]


def test_fields_marked_skip_are_never_written() -> None:
    pdf = (FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()
    s = schema("ujjwala_kyc_v5_en")
    photo = field_by_id(s, "p1-photo")
    assert photo.skip_reason == "photo"
    result = fill_form(pdf, s, {photo.id: FieldFill(text="SHOULD NOT APPEAR")})
    assert [w.kind for w in result.warnings] == ["skipped"]
    assert not changed_mask(render(pdf), render(result.pdf)).any()


def test_fillable_pdf_widgets_are_replaced_by_printed_text() -> None:
    pdf = (FORMS / "derived" / "ujjwala_kyc_v5_en.fillable.pdf").read_bytes()
    s = parse_acroform(pdf)
    assert s is not None
    first = next(f for f in s.fields if f.acro_name == "first_name")
    result = fill_form(pdf, s, {first.id: FieldFill(text="RAMKUMAR")})
    out = pymupdf.open(stream=result.pdf, filetype="pdf")
    assert list(out[0].widgets()) == []
    assert "RAMKUMAR" in out[0].get_text()


def test_unknown_field_ids_are_ignored() -> None:
    pdf = (FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()
    result = fill_form(pdf, schema("ujjwala_kyc_v5_en"), {"no-such-field": FieldFill(text="x")})
    assert result.warnings == ()
    assert not changed_mask(render(pdf), render(result.pdf)).any()


def test_output_is_a_valid_pdf_with_the_same_pages() -> None:
    pdf = (FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()
    result = fill_form(pdf, schema("ujjwala_kyc_v5_en"), {"p1-first-name": FieldFill(text="RAM")})
    assert result.pdf[:5] == b"%PDF-"
    assert pymupdf.open(stream=result.pdf, filetype="pdf").page_count == 2
