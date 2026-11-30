# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportArgumentType=false
# pyright: reportOptionalMemberAccess=false, reportReturnType=false, reportCallIssue=false
"""Photo straightening, tested on a real form rendered, then photographed *synthetically* with a
known perspective, tilt, shadow and background. The warp is the ground truth: after correction the
page must match the original again. (A real phone photo is still welcome as a further check.)"""

from __future__ import annotations

import cv2
import numpy as np
import pytest
from numpy.typing import NDArray

from boli.config.settings import REPO_ROOT
from boli.forms.geometry import detect_regions
from boli.forms.pdfio import open_pdf, render_page
from boli.forms.photo import estimate_tilt_degrees, find_paper_corners, flatten_photo

FORMS = REPO_ROOT / "fixtures" / "forms"


def page_image() -> NDArray[np.uint8]:
    doc = open_pdf((FORMS / "pmjdy_account_opening_hi.pdf").read_bytes())
    png = render_page(doc, 0, max_side_px=1400).png
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)


def photograph(page: NDArray[np.uint8], *, tilt_only: bool = False) -> NDArray[np.uint8]:
    """Put the page on a dark desk, in perspective, with uneven light."""
    h, w = page.shape[:2]
    canvas_w, canvas_h = int(w * 1.4), int(h * 1.25)
    if tilt_only:
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        dst = cv2.getRotationMatrix2D((w / 2, h / 2), 3.0, 1.0)
        return cv2.warpAffine(page, dst, (w, h), borderValue=(255, 255, 255))
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32(
        [
            [canvas_w * 0.18, canvas_h * 0.08],
            [canvas_w * 0.86, canvas_h * 0.04],
            [canvas_w * 0.92, canvas_h * 0.93],
            [canvas_w * 0.10, canvas_h * 0.96],
        ]
    )
    matrix = cv2.getPerspectiveTransform(src, dst)
    desk = np.full((canvas_h, canvas_w, 3), (40, 55, 70), np.uint8)
    warped = cv2.warpPerspective(page, matrix, (canvas_w, canvas_h), borderValue=(0, 0, 0))
    mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), matrix, (canvas_w, canvas_h))
    photo = np.where(mask[..., None] > 0, warped, desk)
    # uneven lighting: darker toward one corner
    ramp = np.linspace(1.0, 0.7, canvas_w, dtype=np.float32)[None, :, None]
    return np.clip(photo.astype(np.float32) * ramp, 0, 255).astype(np.uint8)


def encode(image: NDArray[np.uint8]) -> bytes:
    ok, buf = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 85])
    assert ok
    return buf.tobytes()


def similarity(a: NDArray[np.uint8], b: NDArray[np.uint8]) -> float:
    """Normalised cross-correlation of two pages after resizing to the same size."""
    ga = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    gb = cv2.cvtColor(cv2.resize(b, (ga.shape[1], ga.shape[0])), cv2.COLOR_BGR2GRAY)
    return float(cv2.matchTemplate(ga, gb, cv2.TM_CCOEFF_NORMED)[0][0])


def test_sheet_is_found_against_a_dark_desk() -> None:
    corners = find_paper_corners(photograph(page_image()))
    assert corners is not None
    assert corners.shape == (4, 2)


def test_perspective_is_undone() -> None:
    original = page_image()
    flat = cv2.imdecode(np.frombuffer(flatten_photo(encode(photograph(original))), np.uint8), 1)
    assert similarity(original, flat) > 0.55  # unfixed photos score near zero against the page
    oh, ow = original.shape[:2]
    fh, fw = flat.shape[:2]
    assert abs((fh / fw) - (oh / ow)) < 0.12  # aspect ratio restored to within 12%


def test_the_straightened_photo_still_yields_the_forms_cells() -> None:
    original = page_image()
    _, png = cv2.imencode(".png", original)
    reference = [r for r in detect_regions(png.tobytes()) if r.kind == "cell"]
    flat = flatten_photo(encode(photograph(original)))
    recovered = [r for r in detect_regions(flat) if r.kind == "cell"]
    assert len(recovered) >= 0.6 * len(reference), (len(recovered), len(reference))


def test_a_small_tilt_is_measured_and_removed() -> None:
    tilted = photograph(page_image(), tilt_only=True)
    assert abs(abs(estimate_tilt_degrees(tilted)) - 3.0) < 1.0
    fixed = cv2.imdecode(np.frombuffer(flatten_photo(encode(tilted)), np.uint8), 1)
    assert abs(estimate_tilt_degrees(fixed)) < 1.0


def test_an_already_flat_page_is_left_alone() -> None:
    original = page_image()
    assert abs(estimate_tilt_degrees(original)) < 0.4
    out = cv2.imdecode(np.frombuffer(flatten_photo(encode(original)), np.uint8), 1)
    assert out.shape[:2] == original.shape[:2]


def test_garbage_is_a_clear_error() -> None:
    with pytest.raises(ValueError, match="decodable"):
        flatten_photo(b"not an image")
