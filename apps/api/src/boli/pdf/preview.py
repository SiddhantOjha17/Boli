# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
# (PyMuPDF has incomplete type information.)
"""A clean picture of one page of the blank form, for the browser to draw highlights over."""

from __future__ import annotations

import pymupdf

MIN_WIDTH_PX = 400
MAX_WIDTH_PX = 2600


class NoSuchPageError(IndexError):
    pass


def render_page_png(pdf: bytes, page: int, *, width_px: int = 1400) -> bytes:
    """PNG of page `page` (zero-based), `width_px` wide (clamped to a sensible range)."""
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    if not 0 <= page < doc.page_count:
        raise NoSuchPageError(page)
    target = doc[page]
    width = max(MIN_WIDTH_PX, min(MAX_WIDTH_PX, width_px))
    zoom = width / target.rect.width
    pix = target.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    return pix.tobytes("png")


def render_pages_jpeg(pdf: bytes, *, width_px: int = 1600, quality: int = 86) -> list[bytes]:
    """Every page as a JPEG (smaller than PNG for a full page of text), for the result screen."""
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    width = max(MIN_WIDTH_PX, min(MAX_WIDTH_PX, width_px))
    pages: list[bytes] = []
    for page in doc:
        zoom = width / page.rect.width
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        pages.append(pix.tobytes("jpg", jpg_quality=quality))
    return pages
