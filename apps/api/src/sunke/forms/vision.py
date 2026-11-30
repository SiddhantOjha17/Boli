# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
# (PyMuPDF has incomplete type information.)
"""Reading any form from page images with Claude (vision), into a FormSchema.

Per page we send the clean image and a second copy on which every detected region (table cell,
underline, row of character boxes) is outlined and numbered. Claude names fields and picks region
numbers; the geometry comes from the pixels, not from the model's own coordinates, which proved
imprecise. When the PDF has a text layer its printed lines are sent as extra reading help.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Literal

import pymupdf
from pydantic import BaseModel, Field

from sunke.adapters.llm.base import LLM, ImagePart, TextPart
from sunke.forms.field_types import FieldType
from sunke.forms.geometry import Region, detect_regions, draw_marks
from sunke.forms.pdfio import (
    TextLine,
    content_hash,
    language_of,
    open_pdf,
    page_infos,
    render_page,
    text_lines,
)
from sunke.forms.placement import clear_of_text
from sunke.forms.schema import BBox, FormField, FormSchema, Option, PageInfo, slugify

NORMALIZED_SCALE = 1000.0
MAX_HINT_LINES = 250


class ExtractedOption(BaseModel):
    label: str = Field(description="The option's printed text, exactly as on the form")
    region_id: int | None = Field(
        default=None, description="Number of the outlined region that is this option's tick box"
    )


class ExtractedField(BaseModel):
    label: str = Field(
        description="What the form calls this field, copied exactly in the form's own language "
        "and script (e.g. 'पिता / पति का नाम', not a translation)"
    )
    type: FieldType
    region_ids: list[int] = Field(
        default_factory=lambda: [],
        description="Numbers of the outlined regions that together are the empty area where the "
        "applicant writes this answer. Usually one. Empty only for tick-box groups (use options) "
        "or when no outlined region covers the blank.",
    )
    fallback_box: list[float] | None = Field(
        default=None,
        description="Only when no outlined region covers the blank: [x0,y0,x1,y1] on a 0-1000 "
        "scale relative to the image, origin top-left.",
    )
    options: list[ExtractedOption] = Field(
        default_factory=lambda: [],
        description="For radio/checkbox/select fields: every choice printed on the form",
    )
    required: bool = True
    section: str | None = Field(default=None, description="The section heading it sits under")
    multiline: bool = False
    skip_reason: Literal["office_use", "signature", "photo"] | None = Field(
        default=None,
        description="Set for boxes the applicant must not fill: office use, signature, photo",
    )


class ExtractedPage(BaseModel):
    form_title: str = Field(description="The form's title, in its own language")
    form_purpose: str = Field(
        description="One English sentence: what a person uses this form to do, e.g. 'Open a "
        "zero-balance bank account under the Jan Dhan scheme'"
    )
    fields: list[ExtractedField]


SYSTEM_PROMPT = """You read Indian government forms and list every item an applicant must fill in.

You get two copies of the page: a clean one, and one where every candidate area is outlined and \
numbered (table cells, rows of single-character boxes, and underlines). Refer to areas by these \
numbers. Outlined areas include label cells and decoration as well as blanks: choose only the \
ones that are really empty space to write in.

What counts as a field: a blank, box, cell, line or tick box where the applicant writes or ticks \
something. Printed instructions, declarations, headings and already-printed values are NOT fields.

Rules:
- One entry per answer. In a table, each row's answer cell is its own field; label it with the \
row label (add the column heading if the table has several answer columns).
- Copy each label exactly as printed, in the form's own language and script. Never translate it.
- region_ids: the numbered area(s) that are the blank for this answer. A row of single-character \
boxes is one numbered area. If one answer spans several areas (e.g. first, middle and last name \
cells), list them all. If no numbered area covers the blank, leave region_ids empty and give \
fallback_box instead.
- Choices (Yes/No, Male/Female, categories): one radio field with every option; give each \
option's tick-box area as region_id when it is numbered. Independent tick boxes: type checkbox.
- Areas the applicant must NOT fill (office use, bank use, signature, photograph, thumb \
impression): include them with skip_reason set, so they can be announced to the user.
- type: choose the most specific one. date for any date (date of birth included). aadhaar, pan, \
ifsc, mobile, pin, email, account_number when the label asks for that exact thing. name for a \
person's name, address for a postal address, number for amounts and counts, text otherwise.
- required: false only when the form says optional or the field is clearly conditional.
- section: the heading the field sits under, in the form's language.
- Include every field on this page, in reading order. Do not invent fields that are not there."""


@dataclass(frozen=True)
class PageResult:
    page: int
    extracted: ExtractedPage
    regions: tuple[Region, ...]
    scale: float  # PDF points per image pixel
    lines: tuple[TextLine, ...] = ()  # the page's printed text, when it has a text layer


def _hint_text(lines: list[TextLine], width: float, height: float) -> str:
    rows: list[str] = []
    for ln in lines[:MAX_HINT_LINES]:
        b = ln.bbox
        rows.append(
            f"[{b.x0 / width * NORMALIZED_SCALE:.0f},{b.y0 / height * NORMALIZED_SCALE:.0f},"
            f"{b.x1 / width * NORMALIZED_SCALE:.0f},{b.y1 / height * NORMALIZED_SCALE:.0f}] "
            f"{ln.text}"
        )
    return "\n".join(rows)


async def extract_page(llm: LLM, model: str, doc: pymupdf.Document, index: int) -> PageResult:
    rendered = render_page(doc, index)
    regions = await asyncio.to_thread(detect_regions, rendered.png)
    marked = await asyncio.to_thread(draw_marks, rendered.png, regions)
    lines = text_lines(doc[index])

    intro = (
        f"This is page {index + 1} of {doc.page_count} of a form. The first image is the clean "
        f"page; the second has {len(regions)} numbered outlined areas. List every field the "
        "applicant must fill on this page."
    )
    if lines:
        intro += (
            "\n\nThe PDF's own text layer gives these printed lines with positions (0-1000 scale). "
            "It can be garbled for some scripts; if it disagrees with the image, trust the "
            "image.\n\n" + _hint_text(lines, rendered.width_pt, rendered.height_pt)
        )
    result, _usage = await llm.structured(
        model=model,
        system=SYSTEM_PROMPT,
        content=[ImagePart(rendered.png), ImagePart(marked), TextPart(intro)],
        schema=ExtractedPage,
        max_tokens=16_000,
        screen_for_sensitive=False,  # a blank form: its printed numbers are public
    )
    return PageResult(
        index, result, tuple(regions), rendered.width_pt / rendered.width_px, tuple(lines)
    )


def _union(regions: list[Region], scale: float) -> BBox | None:
    if not regions:
        return None
    return BBox(
        x0=min(r.x0 for r in regions) * scale,
        y0=min(r.y0 for r in regions) * scale,
        x1=max(r.x1 for r in regions) * scale,
        y1=max(r.y1 for r in regions) * scale,
    )


def _fallback_bbox(raw: list[float] | None, width: float, height: float) -> BBox | None:
    if raw is None or len(raw) != 4:
        return None
    x0, y0, x1, y1 = (max(0.0, min(NORMALIZED_SCALE, v)) for v in raw)
    if x1 <= x0 or y1 <= y0:
        return None
    return BBox.from_normalized((x0, y0, x1, y1), width, height, NORMALIZED_SCALE)


def assemble(
    pages: list[PageResult],
    *,
    doc_id: str,
    sizes: tuple[tuple[float, float], ...],
    language: str,
) -> FormSchema:
    """Turn per-page model output into a FormSchema: points, stable ids, reading order."""
    first = min(pages, key=lambda p: p.page).extracted
    collected: list[FormField] = []
    used: set[str] = set()

    for page in sorted(pages, key=lambda p: p.page):
        width, height = sizes[page.page]
        by_id = {r.id: r for r in page.regions}

        def pick(ids: list[int], by_id: dict[int, Region] = by_id) -> list[Region]:
            return [by_id[i] for i in ids if i in by_id]

        built: list[tuple[float, float, FormField]] = []
        for field in page.extracted.fields:
            chosen = pick(field.region_ids)
            bbox = _union(chosen, page.scale) or _fallback_bbox(field.fallback_box, width, height)
            if bbox is not None and page.lines and not any(r.kind == "comb" for r in chosen):
                bbox = clear_of_text(bbox, page.lines)
            options = tuple(
                Option(
                    label=o.label,
                    value=o.label,
                    bbox=_union(pick([o.region_id] if o.region_id else []), page.scale),
                )
                for o in field.options
            )
            if bbox is None and not any(o.bbox for o in options):
                continue  # nowhere to write: not usable
            comb_regions = [r for r in chosen if r.kind == "comb"]
            comb = sum(r.boxes for r in comb_regions) if comb_regions else None
            anchor = bbox or next(o.bbox for o in options if o.bbox)
            base = slugify(field.label)
            n = 1
            field_id = f"p{page.page + 1}-{base}"
            while field_id in used:
                n += 1
                field_id = f"p{page.page + 1}-{base}-{n}"
            used.add(field_id)
            built.append(
                (
                    round(anchor.y0 / 8),
                    anchor.x0,
                    FormField(
                        id=field_id,
                        label=field.label,
                        type=field.type,
                        page=page.page,
                        bbox=bbox,
                        options=options,
                        required=field.required,
                        section=field.section,
                        comb=comb,
                        multiline=field.multiline,
                        skip_reason=field.skip_reason,
                    ),
                )
            )
        # Keep the model's own order: it follows the form's numbering and reading order, which
        # page position alone gets wrong on two-column forms.
        collected.extend(f for _, _, f in built)

    return FormSchema(
        id=doc_id,
        title=first.form_title,
        purpose=first.form_purpose,
        language=language,
        source="vision",
        pages=tuple(PageInfo(width=w, height=h) for w, h in sizes),
        fields=tuple(collected),
    )


async def extract_form(llm: LLM, model: str, data: bytes) -> FormSchema:
    """Read a PDF (any kind: scan, flat with text, garbled text) into a FormSchema."""
    doc = open_pdf(data)
    jobs = (extract_page(llm, model, doc, i) for i in range(doc.page_count))
    results = await asyncio.gather(*jobs)
    sizes = tuple((p.width, p.height) for p in page_infos(doc))
    title = min(results, key=lambda r: r.page).extracted.form_title
    language = language_of(title) if title.strip() else "en"
    return assemble(list(results), doc_id=content_hash(data), sizes=sizes, language=language)
