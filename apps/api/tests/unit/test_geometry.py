"""Region detection on drawn pages (real images made with Pillow) and on a real form."""

from __future__ import annotations

import io
from collections.abc import Callable

from PIL import Image, ImageDraw

from sunke.config.settings import REPO_ROOT
from sunke.forms.geometry import Region, detect_regions, draw_marks
from sunke.forms.pdfio import open_pdf, render_page


def page_png(draw_fn: Callable[[ImageDraw.ImageDraw], None]) -> bytes:
    image = Image.new("L", (900, 1100), 255)
    draw_fn(ImageDraw.Draw(image))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def find(regions: list[Region], x: int, y: int) -> Region | None:
    """The smallest region containing the point."""
    hits = [r for r in regions if r.x0 <= x <= r.x1 and r.y0 <= y <= r.y1]
    return min(hits, key=lambda r: r.width * r.height) if hits else None


def test_table_cells_are_found() -> None:
    def draw(d: ImageDraw.ImageDraw) -> None:
        for row in range(4):
            top = 100 + row * 50
            d.rectangle([60, top, 260, top + 50], outline=0, width=2)  # label column
            d.rectangle([260, top, 800, top + 50], outline=0, width=2)  # answer column

    regions = detect_regions(page_png(draw))
    for row in range(4):
        cell = find(regions, 500, 125 + row * 50)
        assert cell is not None, row
        assert cell.kind == "cell"
        assert abs(cell.x0 - 262) <= 4
        assert abs(cell.x1 - 798) <= 4
        assert abs(cell.y0 - (102 + row * 50)) <= 4


def test_a_row_of_character_boxes_becomes_one_comb_region() -> None:
    def draw(d: ImageDraw.ImageDraw) -> None:
        for i in range(12):
            x = 100 + i * 28
            d.rectangle([x, 300, x + 28, 330], outline=0, width=2)

    regions = detect_regions(page_png(draw))
    combs = [r for r in regions if r.kind == "comb"]
    assert len(combs) == 1
    assert combs[0].boxes == 12
    assert abs(combs[0].x0 - 101) <= 4
    assert abs(combs[0].x1 - (100 + 12 * 28 - 1)) <= 4


def test_a_blank_underline_is_found_with_space_above_it() -> None:
    def draw(d: ImageDraw.ImageDraw) -> None:
        d.line([200, 500, 600, 500], fill=0, width=2)

    regions = detect_regions(page_png(draw))
    lines = [r for r in regions if r.kind == "line"]
    assert len(lines) == 1
    assert lines[0].y1 <= 502 < lines[0].y1 + 4
    assert lines[0].height >= 15  # room to write above the rule


def test_a_rule_with_text_hanging_below_it_is_not_a_blank() -> None:
    """Devanagari words carry a top bar with the letters below it; that bar is not a blank."""

    def draw(d: ImageDraw.ImageDraw) -> None:
        d.line([200, 500, 600, 500], fill=0, width=2)
        for x in range(205, 600, 9):
            d.rectangle([x, 503, x + 4, 520], fill=0)  # dense ink right under the rule

    assert [r for r in detect_regions(page_png(draw)) if r.kind == "line"] == []


def test_ids_are_sequential_from_one_in_reading_order() -> None:
    def draw(d: ImageDraw.ImageDraw) -> None:
        d.rectangle([100, 700, 400, 750], outline=0, width=2)
        d.rectangle([100, 100, 400, 150], outline=0, width=2)

    regions = detect_regions(page_png(draw))
    assert [r.id for r in regions] == list(range(1, len(regions) + 1))
    assert regions[0].y0 < regions[-1].y0


def test_marked_image_is_a_valid_png_of_the_same_size() -> None:
    def draw(d: ImageDraw.ImageDraw) -> None:
        d.rectangle([100, 100, 400, 150], outline=0, width=2)

    png = page_png(draw)
    marked = draw_marks(png, detect_regions(png))
    assert Image.open(io.BytesIO(marked)).size == (900, 1100)


def test_ujjwala_rows_of_character_boxes_are_detected_with_their_counts() -> None:
    """Real form: the First Name row is one long row of single-character boxes."""
    doc = open_pdf((REPO_ROOT / "fixtures/forms/ujjwala_kyc_v5_en.pdf").read_bytes())
    rendered = render_page(doc, 0)
    regions = detect_regions(rendered.png)
    combs = [r for r in regions if r.kind == "comb"]
    assert len(combs) >= 20
    assert any(r.boxes >= 20 for r in combs)
    # The First Name label sits at about x=76..104pt, y=147..157pt: its row must hold a comb.
    scale = rendered.width_px / rendered.width_pt
    row_y = 152 * scale
    row_combs = [r for r in combs if r.y0 <= row_y <= r.y1]
    assert row_combs
