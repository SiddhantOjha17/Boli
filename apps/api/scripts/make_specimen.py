# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false
"""Make the picture on Boli's home screen: the real PMSBY form, filled in by Boli's own writer
with made-up details, one field marked with a highlighter.

Usage (from apps/api):  uv run python scripts/make_specimen.py
Writes apps/web/public/specimen.png. Offline: no paid service is called.
"""

from __future__ import annotations

import pymupdf

from boli.config.settings import REPO_ROOT
from boli.forms.schema import FormSchema
from boli.pdf.writer import FieldFill, fill_form

FORMS = REPO_ROOT / "fixtures" / "forms"
OUT = REPO_ROOT / "apps" / "web" / "public" / "specimen.png"

# made-up person; label start -> what is written
VALUES = {
    "Savings Bank Account No.": "123456789012",
    "1. Name in Full": "Sunita Devi",
    "5. Mobile": "9876543210",
    "2. Address": "12 Rampur Road, Barabanki",
    "6. Aadhar": "234567890124",
    "3. Date of Birth": "15/03/1985",
    "8. Name & Address of the Nominee": "Ram Kumar, husband",
}
HIGHLIGHT_LABEL = "4. Email ID"


def main() -> None:
    pdf = (FORMS / "pmsby_enrolment_en.pdf").read_bytes()
    schema = FormSchema.model_validate_json(
        (FORMS / "schemas" / "pmsby_enrolment_en.schema.json").read_text()
    )
    fills: dict[str, FieldFill] = {}
    target = None
    for field in schema.fields:
        for start, text in VALUES.items():
            if field.label.startswith(start):
                fills[field.id] = FieldFill(text=text)
        if field.label.startswith(HIGHLIGHT_LABEL):
            target = field
    filled = fill_form(pdf, schema, fills).pdf

    doc = pymupdf.open(stream=filled, filetype="pdf")
    page = doc[0]
    assert target is not None
    assert target.bbox is not None
    rect = pymupdf.Rect(target.bbox.x0, target.bbox.y0, target.bbox.x1, target.bbox.y1)
    page.draw_rect(rect, color=None, fill=(1.0, 0.85, 0.3), fill_opacity=0.45)
    page.draw_rect(rect, color=(0.73, 0.27, 0.11), width=1.6)

    clip = pymupdf.Rect(46, 229, 312, 359)
    zoom = 1500 / clip.width
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, alpha=False)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pix.save(OUT)
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB, {pix.width}x{pix.height})")


if __name__ == "__main__":
    main()
