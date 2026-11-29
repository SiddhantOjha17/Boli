# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
# (PyMuPDF has incomplete type information.)
"""A picture of the part of the form where the current answer goes, with that spot highlighted,
so a person can see the form and where their words are being written."""

from __future__ import annotations

import pymupdf

from sunke.forms.schema import BBox, FormField

CONTEXT_ABOVE_PT = 70.0
CONTEXT_BELOW_PT = 70.0
MIN_WINDOW_PT = 150.0
HIGHLIGHT = (1.0, 0.82, 0.0)  # amber


def _boxes(field: FormField) -> list[BBox]:
    return ([field.bbox] if field.bbox else []) + [o.bbox for o in field.options if o.bbox]


def render_field_view(pdf: bytes, field: FormField, *, width_px: int = 900) -> bytes:
    """PNG of the full page width around `field`, the field outlined and tinted."""
    boxes = _boxes(field)
    if not boxes:
        raise ValueError(f"field {field.id} has nowhere on the page to show")
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    page = doc[field.page]

    for box in boxes:
        rect = pymupdf.Rect(box.x0, box.y0, box.x1, box.y1)
        page.draw_rect(rect, color=HIGHLIGHT, fill=HIGHLIGHT, fill_opacity=0.28, width=1.6)

    top = min(b.y0 for b in boxes) - CONTEXT_ABOVE_PT
    bottom = max(b.y1 for b in boxes) + CONTEXT_BELOW_PT
    if bottom - top < MIN_WINDOW_PT:
        middle = (top + bottom) / 2
        top, bottom = middle - MIN_WINDOW_PT / 2, middle + MIN_WINDOW_PT / 2
    # keep the window on the page without shrinking it
    height = bottom - top
    top = max(page.rect.y0, min(top, page.rect.y1 - height))
    clip = pymupdf.Rect(page.rect.x0, top, page.rect.x1, min(page.rect.y1, top + height))

    zoom = width_px / clip.width
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, alpha=False)
    return pix.tobytes("png")
