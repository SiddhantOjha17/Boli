# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
import io

import numpy as np
import pytest
from PIL import Image

from sunke.config.settings import REPO_ROOT
from sunke.forms.schema import FormSchema
from sunke.pdf.preview import HIGHLIGHT, render_field_view

FORMS = REPO_ROOT / "fixtures" / "forms"


def load(name: str) -> tuple[bytes, FormSchema]:
    pdf = (FORMS / f"{name}.pdf").read_bytes()
    schema = FormSchema.model_validate_json((FORMS / "schemas" / f"{name}.schema.json").read_text())
    return pdf, schema


def amber_pixels(png: bytes) -> int:
    pixels = np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(int)
    target = [int(c * 255) for c in HIGHLIGHT]
    close = (
        (np.abs(pixels[..., 0] - target[0]) < 40)
        & (np.abs(pixels[..., 1] - target[1]) < 60)
        & (pixels[..., 2] < 150)
    )
    return int(close.sum())


def test_the_view_shows_the_field_highlighted_in_a_page_wide_crop() -> None:
    pdf, schema = load("pmjdy_account_opening_hi")
    field = next(f for f in schema.fillable_fields() if f.label.startswith("पिता"))
    png = render_field_view(pdf, field, width_px=900)
    image = Image.open(io.BytesIO(png))
    assert image.width == 900
    assert 150 < image.height < 600  # a window around the field, not the whole page
    assert amber_pixels(png) > 2000


def test_the_window_stays_on_the_page_at_the_edges() -> None:
    pdf, schema = load("ujjwala_kyc_v5_en")
    first = schema.fillable_fields()[0]
    last = schema.fillable_fields()[-1]
    for field in (first, last):
        png = render_field_view(pdf, field)
        assert Image.open(io.BytesIO(png)).height > 100
        assert amber_pixels(png) > 100


def test_a_radio_group_highlights_its_option_boxes() -> None:
    pdf, schema = load("ujjwala_kyc_v5_en")
    migrant = next(f for f in schema.fields if f.id == "p1-migrant")
    assert migrant.bbox is None
    assert amber_pixels(render_field_view(pdf, migrant)) > 50


def test_the_original_pdf_is_not_modified() -> None:
    pdf, schema = load("pmjdy_account_opening_hi")
    before = bytes(pdf)
    render_field_view(pdf, schema.fillable_fields()[3])
    assert pdf == before


def test_a_field_with_nowhere_to_show_is_an_error() -> None:
    pdf, schema = load("pmjdy_account_opening_hi")
    nowhere = schema.fillable_fields()[0].model_copy(update={"bbox": None, "options": ()})
    with pytest.raises(ValueError, match="nowhere"):
        render_field_view(pdf, nowhere)
