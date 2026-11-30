from boli.forms.pdfio import TextLine
from boli.forms.placement import clear_of_text
from boli.forms.schema import BBox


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


def test_a_label_wrapping_onto_a_short_second_line_leaves_room_after_it() -> None:
    """The PMSBY nominee box: line one runs the full width, line two is just 'her'."""
    cell = BBox(x0=100, y0=100, x1=500, y1=130)
    long_line = line(102, 101, 498, 111)
    short_line = line(102, 113, 120, 123, "her")
    result = clear_of_text(cell, [long_line, short_line])
    assert result.x0 >= 120
    assert result.y0 >= 112
    assert result.width >= 300


def test_a_numbered_label_split_into_fragments_is_one_row() -> None:
    """'1.' and 'Name in Full' are separate text fragments on the same line."""
    cell = BBox(x0=46, y0=236, x1=307, y1=253)
    result = clear_of_text(cell, [line(50, 235, 58, 244, "1."), line(68, 235, 111, 244, "Name")])
    assert result.x0 >= 111


def test_underscores_drawn_as_a_blank_are_room_to_write_not_text_to_avoid() -> None:
    """The PMSBY nominee cell: the second line is 'her' followed by a long underscore blank."""
    cell = BBox(x0=308, y0=329, x1=569, y1=346)
    label = line(315, 328, 535, 338, "8. Name & Address of the Nominee, if any, and Relationship")
    blank = line(315, 338, 531, 347, "her" + "_" * 52)
    result = clear_of_text(cell, [label, blank])
    assert result.x0 < 345  # right after "her", not after the underscores
    assert result.width > 200


def test_a_line_of_only_underscores_is_ignored() -> None:
    cell = BBox(x0=100, y0=100, x1=400, y1=125)
    assert clear_of_text(cell, [line(102, 110, 398, 120, "_" * 60)]) == cell
