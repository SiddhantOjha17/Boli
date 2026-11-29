# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportArgumentType=false
# (PyMuPDF has incomplete type information.)
"""Writing answers onto the original form, in the form's own script, as a PDF to print.

Everything is drawn as an overlay on the original pages, including for fillable PDFs (their form
widgets are removed first): a printed page needs the text on it, in a font that can shape Indic
scripts, and widget appearance streams cannot do that reliably.
"""

from __future__ import annotations

import html
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import pymupdf
import regex

from sunke.forms.schema import BBox, FormField, FormSchema
from sunke.pdf.fonts import FONT_DIR, LATIN_FONT, font_stem_for_script
from sunke.text import detect_script

MAX_FONT_PT = 10.0
MIN_FONT_PT = 5.5
PADDING_PT = 1.0
INK = "#0a1f66"  # dark blue: reads as pen ink and is distinct from the form's black print


@dataclass(frozen=True)
class FieldFill:
    """What to write for one field. For tick-box groups set `choice` to the option's label."""

    text: str | None = None
    choice: str | None = None
    checked: bool | None = None  # for a single checkbox


@dataclass(frozen=True)
class FillWarning:
    field_id: str
    kind: Literal["too_long_for_boxes", "text_shrunk_below_minimum", "no_such_option", "skipped"]
    detail: str


@dataclass(frozen=True)
class FillResult:
    pdf: bytes
    warnings: tuple[FillWarning, ...]


def graphemes(text: str) -> list[str]:
    """User-perceived characters: an Indic conjunct like 'क्ष' is one, not three."""
    return regex.findall(r"\X", text)


def _css_for(text: str) -> str:
    """@font-face rules: the font for the text's script, with Latin as the fallback for digits
    and any Latin letters mixed in."""
    script = detect_script(text) or "LATIN"
    primary = font_stem_for_script(script)
    faces = [f"@font-face {{ font-family: 'primary'; src: url('{primary}.ttf'); }}"]
    families = "primary"
    if primary != LATIN_FONT:
        faces.append(f"@font-face {{ font-family: 'latin'; src: url('{LATIN_FONT}.ttf'); }}")
        families = "primary, latin"
    return (
        " ".join(faces) + f" * {{ font-family: {families}; color: {INK}; margin: 0; padding: 0; }}"
    )


def _write_text(
    page: pymupdf.Page,
    rect: pymupdf.Rect,
    text: str,
    archive: pymupdf.Archive,
    *,
    multiline: bool,
) -> float:
    """Write `text` into `rect`, shrinking to fit. Returns the font size used in points, or 0.0
    if it did not fit even at the smallest scale."""
    size = max(MIN_FONT_PT, min(MAX_FONT_PT, rect.height * 0.8))
    body = html.escape(text)
    if not multiline:
        body = f'<div style="white-space: nowrap;">{body}</div>'
        band = size * 1.5
        if rect.height > band:  # a tall cell: write on a centred line, not hugging the top
            middle = (rect.y0 + rect.y1) / 2
            rect = pymupdf.Rect(rect.x0, middle - band / 2, rect.x1, middle + band / 2)
    css = _css_for(text) + f" * {{ font-size: {size}pt; line-height: 1.15; }}"
    spare, scale = page.insert_htmlbox(rect, body, css=css, archive=archive, scale_low=0.4)
    return size * scale if spare >= 0 else 0.0


def _draw_tick(page: pymupdf.Page, box: BBox) -> None:
    pad = min(box.width, box.height) * 0.18
    x0, y0, x1, y1 = box.x0 + pad, box.y0 + pad, box.x1 - pad, box.y1 - pad
    shape = page.new_shape()
    shape.draw_polyline(
        [
            pymupdf.Point(x0, y0 + (y1 - y0) * 0.55),
            pymupdf.Point(x0 + (x1 - x0) * 0.38, y1),
            pymupdf.Point(x1, y0),
        ]
    )
    shape.finish(
        color=pymupdf.utils.getColor("navy"), width=max(1.0, box.height * 0.12), closePath=False
    )
    shape.commit()


def _rect(box: BBox, pad: float = PADDING_PT) -> pymupdf.Rect:
    return pymupdf.Rect(box.x0 + pad, box.y0 + pad / 2, box.x1 - pad, box.y1 - pad / 2)


def _fill_comb(
    page: pymupdf.Page,
    field: FormField,
    box: BBox,
    text: str,
    archive: pymupdf.Archive,
    warnings: list[FillWarning],
) -> None:
    assert field.comb is not None
    chars = graphemes(text.replace(" ", "") if field.comb >= len(text.replace(" ", "")) else text)
    if len(chars) > field.comb:
        warnings.append(
            FillWarning(
                field.id,
                "too_long_for_boxes",
                f"{len(chars)} characters do not fit {field.comb} boxes; the rest were left out",
            )
        )
        chars = chars[: field.comb]
    cell_w = box.width / field.comb
    for i, ch in enumerate(chars):
        cell = pymupdf.Rect(box.x0 + i * cell_w, box.y0, box.x0 + (i + 1) * cell_w, box.y1)
        inner = pymupdf.Rect(cell.x0 + 0.5, cell.y0 + 0.5, cell.x1 - 0.5, cell.y1 - 0.5)
        centred = f'<div style="text-align: center; white-space: nowrap;">{html.escape(ch)}</div>'
        size = max(MIN_FONT_PT, min(MAX_FONT_PT, box.height * 0.7, cell_w * 0.9))
        css = _css_for(ch) + f" * {{ font-size: {size}pt; line-height: 1.1; }}"
        page.insert_htmlbox(inner, centred, css=css, archive=archive, scale_low=0.4)


def fill_form(pdf: bytes, schema: FormSchema, values: Mapping[str, FieldFill]) -> FillResult:
    """Write `values` (field id -> what to write) onto the form. Unknown ids are ignored; fields
    flagged skip (office use, signature, photo) are never written, even if a value is given."""
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    archive = pymupdf.Archive(str(FONT_DIR))
    warnings: list[FillWarning] = []

    for page in doc:
        for widget in list(page.widgets()):
            page.delete_widget(widget)

    for field in schema.fields:
        fill = values.get(field.id)
        if fill is None:
            continue
        if not field.fillable:
            warnings.append(FillWarning(field.id, "skipped", f"{field.skip_reason}: not written"))
            continue
        page = doc[field.page]

        if field.options and fill.choice is not None:
            match = next(
                (o for o in field.options if o.label == fill.choice or o.value == fill.choice), None
            )
            if match is None or match.bbox is None:
                warnings.append(FillWarning(field.id, "no_such_option", repr(fill.choice)))
            else:
                _draw_tick(page, match.bbox)
            continue

        if field.bbox is None:
            continue
        if fill.checked is not None:
            if fill.checked:
                _draw_tick(page, field.bbox)
            continue
        if not fill.text:
            continue

        if field.comb:
            _fill_comb(page, field, field.bbox, fill.text, archive, warnings)
        else:
            scale = _write_text(
                page, _rect(field.bbox), fill.text, archive, multiline=field.multiline
            )
            if (
                scale == 0.0
                or scale * max(MIN_FONT_PT, min(MAX_FONT_PT, field.bbox.height * 0.8)) < MIN_FONT_PT
            ):
                warnings.append(
                    FillWarning(
                        field.id,
                        "text_shrunk_below_minimum",
                        "the text is too long for its box even at the smallest size",
                    )
                )

    return FillResult(doc.tobytes(garbage=3, deflate=True), tuple(warnings))
