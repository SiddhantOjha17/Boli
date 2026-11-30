# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
import io

import numpy as np
import pytest
from PIL import Image

from boli.config.settings import REPO_ROOT
from boli.pdf.preview import NoSuchPageError, render_page_png, render_pages_jpeg

FORMS = REPO_ROOT / "fixtures" / "forms"


def png_size(data: bytes) -> tuple[int, int]:
    return Image.open(io.BytesIO(data)).size


def test_a_page_renders_at_the_requested_width_with_the_right_shape() -> None:
    pdf = (FORMS / "pmjdy_account_opening_hi.pdf").read_bytes()  # 492 x 738 pt
    width, height = png_size(render_page_png(pdf, 0, width_px=1000))
    assert width == 1000
    assert height == pytest.approx(1000 * 738 / 492, abs=2)


def test_the_width_is_kept_within_sensible_limits() -> None:
    pdf = (FORMS / "pmsby_enrolment_en.pdf").read_bytes()
    assert png_size(render_page_png(pdf, 0, width_px=10))[0] == 400
    assert png_size(render_page_png(pdf, 0, width_px=99_999))[0] == 2600


def test_the_second_page_of_a_two_page_form_renders() -> None:
    pdf = (FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()
    assert render_page_png(pdf, 1, width_px=800)[:4] == b"\x89PNG"


def test_a_missing_page_is_an_error() -> None:
    pdf = (FORMS / "pmsby_enrolment_en.pdf").read_bytes()
    with pytest.raises(NoSuchPageError):
        render_page_png(pdf, 3)
    with pytest.raises(NoSuchPageError):
        render_page_png(pdf, -1)


def test_the_page_is_clean_no_highlight_is_drawn_into_it() -> None:
    pdf = (FORMS / "pmsby_enrolment_en.pdf").read_bytes()
    image = Image.open(io.BytesIO(render_page_png(pdf, 0))).convert("RGB")
    pixels = np.asarray(image).astype(int)
    amber = (pixels[..., 0] > 240) & (pixels[..., 1] > 180) & (pixels[..., 1] < 235)
    amber &= pixels[..., 2] < 120
    assert int(amber.sum()) < 50  # the form itself has no yellow ink to speak of


def test_every_page_of_a_result_renders_as_a_jpeg() -> None:
    pdf = (FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()
    pages = render_pages_jpeg(pdf, width_px=900)
    assert len(pages) == 2
    for page in pages:
        assert page[:3] == b"\xff\xd8\xff"
        assert png_size(page)[0] == 900
