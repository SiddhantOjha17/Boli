from sunke.forms.pdfio import TextLine
from sunke.forms.placement import clear_of_text
from sunke.forms.schema import BBox


def line(x0: float, y0: float, x1: float, y1: float, text: str = "label") -> TextLine:
    return TextLine(text, BBox(x0=x0, y0=y0, x1=x1, y1=y1))


CELL = BBox(x0=100, y0=100, x1=400, y1=125)


def test_a_box_with_no_text_inside_is_unchanged() -> None:
    assert clear_of_text(CELL, [line(100, 300, 200, 310)]) == CELL


def test_a_label_on_the_left_leaves_the_space_to_its_right() -> None:
    result = clear_of_text(CELL, [line(102, 102, 190, 112)])
    assert result.x0 >= 190
    assert result.x1 == CELL.x1
    assert (result.y0, result.y1) == (CELL.y0, CELL.y1)


def test_a_label_at_the_top_of_a_tall_cell_leaves_the_space_below() -> None:
    tall = BBox(x0=100, y0=100, x1=200, y1=180)  # narrow and tall: below is the bigger free area
    result = clear_of_text(tall, [line(102, 102, 190, 112)])
    assert result.y0 >= 112
    assert (result.x0, result.x1) == (tall.x0, tall.x1)


def test_the_larger_free_area_wins() -> None:
    wide_short = BBox(x0=100, y0=100, x1=500, y1=122)
    result = clear_of_text(wide_short, [line(102, 102, 160, 112)])
    assert result.width > result.height  # beside, not the thin strip below


def test_text_filling_the_box_leaves_it_unchanged_rather_than_empty() -> None:
    assert clear_of_text(CELL, [line(100, 100, 400, 125)]) == CELL


def test_a_line_only_grazing_the_edge_is_ignored() -> None:
    graze = line(100, 124, 300, 140)  # almost entirely below the box
    assert clear_of_text(CELL, [graze]) == CELL


def test_the_result_never_extends_beyond_the_original_box() -> None:
    result = clear_of_text(CELL, [line(102, 102, 190, 112)])
    assert result.x0 >= CELL.x0
    assert result.x1 <= CELL.x1
    assert result.y0 >= CELL.y0
    assert result.y1 <= CELL.y1
