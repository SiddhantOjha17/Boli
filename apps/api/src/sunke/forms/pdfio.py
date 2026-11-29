# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportAttributeAccessIssue=false
# pyright: reportUnnecessaryComparison=false, reportUnnecessaryContains=false
# pyright: reportArgumentType=false
# PyMuPDF ships incomplete type information; this module is the boundary that turns its
# output into typed models.
"""Reading PDFs: opening, rendering pages to images, extracting text with positions."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import pymupdf

from sunke.config.languages import get_registry
from sunke.forms.schema import BBox, PageInfo
from sunke.text import detect_script

# What Claude's vision works best at: the longest side around 1500 px.
DEFAULT_MAX_SIDE_PX = 1568


class PdfError(ValueError):
    """The bytes are not a usable PDF."""


def content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def open_pdf(data: bytes) -> pymupdf.Document:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
        raise PdfError(f"not a readable PDF: {exc}") from exc
    if doc.page_count == 0:
        raise PdfError("PDF has no pages")
    return doc


def page_infos(doc: pymupdf.Document) -> tuple[PageInfo, ...]:
    return tuple(PageInfo(width=p.rect.width, height=p.rect.height) for p in doc)


@dataclass(frozen=True)
class RenderedPage:
    png: bytes
    width_px: int
    height_px: int
    width_pt: float
    height_pt: float


def render_page(
    doc: pymupdf.Document, index: int, max_side_px: int = DEFAULT_MAX_SIDE_PX
) -> RenderedPage:
    page = doc[index]
    zoom = max_side_px / max(page.rect.width, page.rect.height)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    return RenderedPage(
        png=pix.tobytes("png"),
        width_px=pix.width,
        height_px=pix.height,
        width_pt=page.rect.width,
        height_pt=page.rect.height,
    )


@dataclass(frozen=True)
class TextLine:
    text: str
    bbox: BBox


def text_lines(page: pymupdf.Page) -> list[TextLine]:
    """Lines of text with their boxes, top to bottom. Empty if the page is a scan."""
    lines: list[TextLine] = []
    raw = page.get_text("dict")
    for block in raw.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            text = "".join(span["text"] for span in line["spans"]).strip()
            x0, y0, x1, y1 = line["bbox"]
            if text and x1 > x0 and y1 > y0:
                lines.append(TextLine(text, BBox(x0=x0, y0=y0, x1=x1, y1=y1)))
    return sorted(lines, key=lambda ln: (round(ln.bbox.y0), ln.bbox.x0))


def language_of(text: str) -> str:
    """Best-guess language id for text, from its script. Devanagari means Hindi (Marathi shares
    the script and is indistinguishable here); unknown or Latin text means English."""
    script = detect_script(text)
    if script is None:
        return "en"
    for lang in get_registry().languages:
        if lang.script == script:
            return lang.id
    return "en"


@dataclass(frozen=True)
class Word:
    text: str
    bbox: BBox


def words(page: pymupdf.Page) -> list[Word]:
    out: list[Word] = []
    for x0, y0, x1, y1, text, *_ in page.get_text("words"):
        if text.strip() and x1 > x0 and y1 > y0:
            out.append(Word(text, BBox(x0=x0, y0=y0, x1=x1, y1=y1)))
    return out


def word_beside(box: BBox, page_words: list[Word], max_gap: float = 14.0) -> str | None:
    """The printed word next to a tick box on the same row, on either side: its option label.

    Forms put the label either before or after the box, so both sides are considered and the
    nearer word wins (the right side on a tie, which is the more common layout).
    """
    best: tuple[float, Word] | None = None
    for w in page_words:
        same_row = min(w.bbox.y1, box.y1) - max(w.bbox.y0, box.y0) > 0.4 * box.height
        if not same_row:
            continue
        right_gap = w.bbox.x0 - box.x1
        left_gap = box.x0 - w.bbox.x1
        if -2 <= right_gap <= max_gap:
            gap = right_gap - 0.01  # nudge so the right side wins a tie
        elif -2 <= left_gap <= max_gap:
            gap = left_gap
        else:
            continue
        if best is None or gap < best[0]:
            best = (gap, w)
    return best[1].text if best else None


def guess_title(page: pymupdf.Page) -> str | None:
    """The line set in the largest type on the page, which is usually the form's title."""
    best: tuple[float, str] | None = None
    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            text = "".join(s["text"] for s in line["spans"]).strip()
            size = max((s["size"] for s in line["spans"]), default=0.0)
            if len(text) >= 4 and (best is None or size > best[0]):
                best = (size, text)
    return best[1] if best else None
