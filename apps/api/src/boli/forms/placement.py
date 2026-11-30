"""Keeping an answer box clear of the form's own printed text.

Some forms put a label and its blank in one table cell ("1. Name in Full" with room to write
beside or below it). A box drawn around the whole cell would have the answer written on top of the
label, so the box is shrunk to the larger free area: right of the printed text, or below it.
"""

from __future__ import annotations

from collections.abc import Sequence

from boli.forms.pdfio import TextLine
from boli.forms.schema import BBox

MARGIN_PT = 2.0
ROW_TOLERANCE_PT = 3.0  # text fragments this close in height belong to the same line
MIN_WIDTH_PT = 40.0
MIN_HEIGHT_PT = 7.0
MIN_OVERLAP = 0.3  # share of a text line that must lie inside the box to count as "in" it


def _overlap_share(box: BBox, line: BBox) -> float:
    ix = max(0.0, min(box.x1, line.x1) - max(box.x0, line.x0))
    iy = max(0.0, min(box.y1, line.y1) - max(box.y0, line.y0))
    return (ix * iy) / line.area if line.area > 0 else 0.0


_BLANK_CHARS = "_ .\u2026"


def _ink(line: TextLine) -> BBox | None:
    """The part of a printed line that is real text. Forms draw blanks with underscores in the
    text layer ("her_________"); those are where the answer goes, not text to avoid. A line made
    only of such characters has no ink at all."""
    stripped = line.text.rstrip(_BLANK_CHARS)
    if not stripped.strip(_BLANK_CHARS):
        return None
    if stripped == line.text:
        return line.bbox
    keep = len(stripped) / len(line.text)
    b = line.bbox
    return BBox(x0=b.x0, y0=b.y0, x1=max(b.x0 + 1.0, b.x0 + b.width * keep), y1=b.y1)


def clear_of_text(box: BBox, lines: Sequence[TextLine]) -> BBox:
    """The part of `box` free of printed text: beside it or below it, whichever is larger. If the
    box holds no text, or no free part is big enough to write in, it is returned unchanged."""
    inks = [ink for ink in (_ink(ln) for ln in lines) if ink is not None]
    inside = [ink for ink in inks if _overlap_share(box, ink) >= MIN_OVERLAP]
    if not inside:
        return box
    right_of = max(b.x1 for b in inside) + MARGIN_PT
    below = max(b.y1 for b in inside) + MARGIN_PT
    candidates: list[BBox] = []
    # A label that wraps onto a second, shorter line ("... with him / her") leaves room after that
    # last line, which is where a person would write.
    last_top = max(b.y0 for b in inside)
    last_row = [b for b in inside if b.y0 >= last_top - ROW_TOLERANCE_PT]  # fragments of one line
    after_last = max(b.x1 for b in last_row) + MARGIN_PT
    if box.x1 - after_last >= MIN_WIDTH_PT and box.y1 - last_top >= MIN_HEIGHT_PT:
        candidates.append(BBox(x0=after_last, y0=last_top, x1=box.x1, y1=box.y1))
    if box.x1 - right_of >= MIN_WIDTH_PT:
        candidates.append(BBox(x0=right_of, y0=box.y0, x1=box.x1, y1=box.y1))
    if box.y1 - below >= MIN_HEIGHT_PT:
        candidates.append(BBox(x0=box.x0, y0=below, x1=box.x1, y1=box.y1))
    return max(candidates, key=lambda c: c.area) if candidates else box
