# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
# (PyMuPDF has incomplete type information.)
"""Turning an upload (PDF or photo) into a PDF the rest of the pipeline can read."""

from __future__ import annotations

import pymupdf

from sunke.forms.pdfio import PdfError
from sunke.forms.photo import flatten_photo

A4_WIDTH_PT = 595.0


def kind_of(data: bytes) -> str:
    """'pdf', 'png', 'jpeg', or raise."""
    if data[:5] == b"%PDF-":
        return "pdf"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    raise PdfError("unsupported file: send a PDF, PNG or JPEG")


def to_pdf(data: bytes) -> bytes:
    """Return PDF bytes. A PDF passes through unchanged; a photo is straightened and becomes a
    one-page PDF whose page is the picture, scaled to A4 width, so field positions are in the
    same units everywhere."""
    if kind_of(data) == "pdf":
        return data
    try:
        data = flatten_photo(data)
    except ValueError as exc:
        raise PdfError(f"not a readable image: {exc}") from exc
    try:
        pix = pymupdf.Pixmap(data)
    except (RuntimeError, ValueError) as exc:
        raise PdfError(f"not a readable image: {exc}") from exc
    height_pt = A4_WIDTH_PT * pix.height / pix.width
    doc = pymupdf.open()
    page = doc.new_page(width=A4_WIDTH_PT, height=height_pt)
    page.insert_image(page.rect, stream=data)
    return doc.tobytes()
