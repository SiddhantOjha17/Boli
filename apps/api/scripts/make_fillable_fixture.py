"""Build a fillable (AcroForm) test fixture from a real government form.

No official fillable PDF was found (see fixtures/forms/README.md), so this adds real PDF widgets
to the real Ujjwala KYC form at the positions of its printed boxes. The parser is then tested
against a genuine AcroForm made by a real PDF library, not a hand-written imitation.

Usage (from apps/api):  uv run python scripts/make_fillable_fixture.py
"""

from __future__ import annotations

from pathlib import Path

import pymupdf

FORMS = Path(__file__).resolve().parents[3] / "fixtures" / "forms"
SOURCE = FORMS / "ujjwala_kyc_v5_en.pdf"
TARGET = FORMS / "derived" / "ujjwala_kyc_v5_en.fillable.pdf"


def text_widget(
    page: pymupdf.Page, name: str, label: str, rect: tuple[float, float, float, float], **kw: object
) -> None:
    widget = pymupdf.Widget()
    widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
    widget.field_name = name
    widget.field_label = label
    widget.rect = pymupdf.Rect(rect)
    widget.text_fontsize = 9
    for key, value in kw.items():
        setattr(widget, key, value)
    page.add_widget(widget)


def main() -> None:
    doc = pymupdf.open(SOURCE)
    page = doc[0]
    text_widget(page, "first_name", "First Name", (150, 146, 330, 158), text_maxlen=40)
    text_widget(page, "middle_name", "Middle Name", (150, 158, 330, 170), text_maxlen=40)
    text_widget(page, "last_name", "Last Name", (150, 170, 330, 181), text_maxlen=40)
    text_widget(page, "aadhaar", "Aadhaar", (150, 181, 330, 192), text_maxlen=12)
    text_widget(page, "mobile", "Mobile", (150, 192, 330, 204), text_maxlen=10)
    text_widget(page, "pin_code", "Pin Code", (395, 288, 500, 299), text_maxlen=6)
    text_widget(page, "email", "E-mail ID", (395, 300, 560, 311), text_maxlen=60)
    text_widget(page, "account_number", "Bank Account Number", (150, 505, 330, 516), text_maxlen=18)
    text_widget(page, "office_use_ref", "For office use only", (420, 20, 560, 32))

    sig = pymupdf.Widget()
    sig.field_type = pymupdf.PDF_WIDGET_TYPE_SIGNATURE
    sig.field_name = "applicant_signature"
    sig.field_label = "Signature"
    sig.rect = pymupdf.Rect(400, 800, 560, 830)
    page.add_widget(sig)

    for i, (value, x) in enumerate((("Yes", 233), ("No", 289))):
        radio = pymupdf.Widget()
        radio.field_type = pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON
        radio.field_name = "migrant"
        radio.field_label = "Migrant"
        radio.rect = pymupdf.Rect(x, 124 + i * 0.0, x + 9, 133)
        radio.button_caption = value
        page.add_widget(radio)

    box = pymupdf.Widget()
    box.field_type = pymupdf.PDF_WIDGET_TYPE_CHECKBOX
    box.field_name = "declaration_14_points"
    box.field_label = "14 point declaration enclosed"
    box.rect = pymupdf.Rect(470, 565, 480, 575)
    page.add_widget(box)

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    doc.save(TARGET, garbage=3, deflate=True)
    print(f"wrote {TARGET} ({TARGET.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
