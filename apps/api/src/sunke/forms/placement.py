"""Keeping an answer box clear of the form's own printed text.

Some forms put a label and its blank in one table cell ("1. Name in Full" with room to write
beside or below it). A box drawn around the whole cell would have the answer written on top of the
label, so the box is shrunk to the larger free area: right of the printed text, or below it.
"""

from __future__ import annotations

from collections.abc import Sequence

from sunke.forms.pdfio import TextLine
from sunke.forms.schema import BBox

MARGIN_PT = 2.0
MIN_WIDTH_PT = 40.0
MIN_HEIGHT_PT = 9.0
MIN_OVERLAP = 0.3  # share of a text line that must lie inside the box to count as "in" it


def _overlap_share(box: BBox, line: BBox) -> float:
    ix = max(0.0, min(box.x1, line.x1) - max(box.x0, line.x0))
    iy = max(0.0, min(box.y1, line.y1) - max(box.y0, line.y0))
    return (ix * iy) / line.area if line.area > 0 else 0.0


def clear_of_text(box: BBox, lines: Sequence[TextLine]) -> BBox:
    """The part of `box` free of printed text: beside it or below it, whichever is larger. If the
    box holds no text, or no free part is big enough to write in, it is returned unchanged."""
    inside = [ln.bbox for ln in lines if _overlap_share(box, ln.bbox) >= MIN_OVERLAP]
    if not inside:
        return box
    right_of = max(b.x1 for b in inside) + MARGIN_PT
    below = max(b.y1 for b in inside) + MARGIN_PT
    candidates: list[BBox] = []
    if box.x1 - right_of >= MIN_WIDTH_PT:
        candidates.append(BBox(x0=right_of, y0=box.y0, x1=box.x1, y1=box.y1))
    if box.y1 - below >= MIN_HEIGHT_PT:
        candidates.append(BBox(x0=box.x0, y0=below, x1=box.x1, y1=box.y1))
    return max(candidates, key=lambda c: c.area) if candidates else box
