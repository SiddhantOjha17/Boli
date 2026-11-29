# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false, reportAttributeAccessIssue=false
# pyright: reportUnnecessaryComparison=false, reportUnnecessaryContains=false
# pyright: reportArgumentType=false, reportAssignmentType=false
# PyMuPDF ships incomplete type information; this module is the boundary that turns its
# output into typed models.
"""Reading fillable (AcroForm) PDFs directly: exact field names, boxes, types and limits."""

from __future__ import annotations

import re
from collections import defaultdict

import pymupdf

from sunke.forms.field_types import FieldType
from sunke.forms.pdfio import (
    TextLine,
    Word,
    guess_title,
    language_of,
    open_pdf,
    page_infos,
    text_lines,
    word_beside,
    words,
)
from sunke.forms.schema import (
    BBox,
    FormField,
    FormSchema,
    Option,
    SkipReason,
    slugify,
)

_COMB_FLAG = 1 << 24
_MULTILINE_FLAG = 1 << 12
_REQUIRED_FLAG = 1 << 1

# Keyword rules for the semantic type of a text box, from its label and PDF name. Order matters:
# the first match wins. The vision path asks the model instead; this is the cheap deterministic
# path for fillable forms, and anything it cannot place stays plain TEXT.
_TYPE_RULES: tuple[tuple[re.Pattern[str], FieldType], ...] = (
    (re.compile(r"aadh?a+r|uid", re.I), FieldType.AADHAAR),
    (re.compile(r"\bpan\b|permanent account", re.I), FieldType.PAN),
    (re.compile(r"ifsc", re.I), FieldType.IFSC),
    (re.compile(r"mobile|phone|contact no|cell", re.I), FieldType.MOBILE),
    (re.compile(r"pin ?code|pincode|postal|zip", re.I), FieldType.PIN),
    (re.compile(r"e-?mail", re.I), FieldType.EMAIL),
    (re.compile(r"account (no|number)|a/c", re.I), FieldType.ACCOUNT_NUMBER),
    (re.compile(r"date of birth|dob|birth date|\bdate\b", re.I), FieldType.DATE),
    (re.compile(r"address", re.I), FieldType.ADDRESS),
    (re.compile(r"\bname\b", re.I), FieldType.NAME),
    (re.compile(r"amount|income|salary|rupees|age", re.I), FieldType.NUMBER),
)
_OFFICE_USE = re.compile(r"office use|for office|official use", re.I)


def infer_field_type(label: str, name: str) -> FieldType:
    haystack = f"{label} {name.replace('_', ' ')}"
    for pattern, field_type in _TYPE_RULES:
        if pattern.search(haystack):
            return field_type
    return FieldType.TEXT


def _nearest_label(rect: pymupdf.Rect, lines: list[TextLine]) -> str | None:
    """The printed text just left of, or just above, a box: its human label."""
    best: tuple[float, str] | None = None
    for line in lines:
        b = line.bbox
        same_row = min(b.y1, rect.y1) - max(b.y0, rect.y0) > 0.4 * min(b.height, rect.height)
        left_gap = rect.x0 - b.x1
        above_gap = rect.y0 - b.y1
        above_aligned = b.x0 < rect.x1 and b.x1 > rect.x0
        if same_row and 0 <= left_gap <= 200:
            distance = left_gap
        elif above_aligned and 0 <= above_gap <= 25:
            distance = above_gap + 50  # prefer a label on the same row
        else:
            continue
        if best is None or distance < best[0]:
            best = (distance, line.text)
    return best[1] if best else None


def _bbox(rect: pymupdf.Rect) -> BBox:
    return BBox(x0=rect.x0, y0=rect.y0, x1=rect.x1, y1=rect.y1)


def _radio_option(widget: pymupdf.Widget, index: int, page_words: list[Word]) -> Option:
    box = _bbox(widget.rect)
    label = widget.button_caption or word_beside(box, page_words) or f"option {index + 1}"
    on_state = widget.on_state()
    value = on_state if isinstance(on_state, str) else label
    return Option(label=label, value=value, bbox=box)


def parse_acroform(data: bytes) -> FormSchema | None:
    """Parse a fillable PDF into a FormSchema. Returns None if the PDF has no form fields."""
    doc = open_pdf(data)
    # Keep the page objects alive: a widget only holds a weak reference to its page.
    pages = [doc[i] for i in range(doc.page_count)]
    widgets_by_page: list[list[pymupdf.Widget]] = [list(p.widgets()) for p in pages]
    if not any(widgets_by_page):
        return None

    from sunke.forms.pdfio import content_hash

    fields: list[FormField] = []
    used_ids: set[str] = set()

    def unique_id(base: str) -> str:
        candidate, n = base, 2
        while candidate in used_ids:
            candidate, n = f"{base}-{n}", n + 1
        used_ids.add(candidate)
        return candidate

    for page_index, widgets in enumerate(widgets_by_page):
        lines = text_lines(pages[page_index])
        page_words = words(pages[page_index])
        groups: dict[str, list[pymupdf.Widget]] = defaultdict(list)
        order: list[str] = []
        for w in widgets:
            if w.field_type_string == "Button":
                continue  # push buttons are not answers
            if w.field_name not in groups:
                order.append(w.field_name)
            groups[w.field_name].append(w)

        for name in order:
            group = groups[name]
            first = group[0]
            label = (first.field_label or "").strip() or _nearest_label(first.rect, lines) or name
            kind = first.field_type_string
            skip: SkipReason | None = None
            if kind == "Signature":
                skip = "signature"
            elif _OFFICE_USE.search(label) or _OFFICE_USE.search(name):
                skip = "office_use"

            options: tuple[Option, ...] = ()
            bbox: BBox | None = _bbox(first.rect)
            comb: int | None = None
            max_length = first.text_maxlen or None
            field_type: FieldType

            if kind == "RadioButton":
                field_type = FieldType.RADIO
                bbox = None
                options = tuple(_radio_option(w, i, page_words) for i, w in enumerate(group))
            elif kind == "CheckBox":
                field_type = FieldType.CHECKBOX
            elif kind in ("ComboBox", "ListBox"):
                field_type = FieldType.SELECT
                options = tuple(
                    Option(label=str(c), value=str(c)) for c in (first.choice_values or [])
                )
            else:
                field_type = infer_field_type(label, name)
                if first.field_flags & _COMB_FLAG and max_length:
                    comb = max_length

            fields.append(
                FormField(
                    id=unique_id(slugify(name or label)),
                    label=label,
                    type=field_type,
                    page=page_index,
                    bbox=bbox,
                    options=options,
                    required=bool(first.field_flags & _REQUIRED_FLAG),
                    max_length=max_length,
                    comb=comb,
                    multiline=bool(first.field_flags & _MULTILINE_FLAG),
                    skip_reason=skip,
                    acro_name=name,
                )
            )

    page0_text = " ".join(ln.text for ln in text_lines(doc[0])[:40])
    title = ((doc.metadata or {}).get("title") or "").strip()
    title = title or guess_title(pages[0]) or "Untitled form"
    return FormSchema(
        id=content_hash(data),
        title=title,
        purpose=title,
        language=language_of(page0_text),
        source="acroform",
        pages=page_infos(doc),
        fields=tuple(fields),
    )
