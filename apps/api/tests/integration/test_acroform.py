"""AcroForm parser against a real fillable PDF (real form + real widgets, see
scripts/make_fillable_fixture.py) and against forms that are not fillable."""

from __future__ import annotations

import pytest

from sunke.config.settings import REPO_ROOT
from sunke.forms.acroform import infer_field_type, parse_acroform
from sunke.forms.field_types import FieldType
from sunke.forms.pdfio import PdfError
from sunke.forms.schema import FormSchema

FORMS = REPO_ROOT / "fixtures" / "forms"
FILLABLE = FORMS / "derived" / "ujjwala_kyc_v5_en.fillable.pdf"


@pytest.fixture(scope="module")
def schema() -> FormSchema:
    parsed = parse_acroform(FILLABLE.read_bytes())
    assert parsed is not None
    return parsed


def by_name(schema: FormSchema, acro_name: str):
    return next(f for f in schema.fields if f.acro_name == acro_name)


def test_flat_forms_have_no_acroform() -> None:
    for name in ("ujjwala_kyc_v5_en.pdf", "pmjdy_account_opening_hi.pdf"):
        assert parse_acroform((FORMS / name).read_bytes()) is None


def test_garbage_is_a_clear_error() -> None:
    with pytest.raises(PdfError):
        parse_acroform(b"definitely not a pdf")


def test_form_metadata(schema: FormSchema) -> None:
    assert schema.source == "acroform"
    assert schema.language == "en"
    assert "ujjwala" in schema.title.lower()
    assert len(schema.pages) == 2
    assert len(schema.id) == 16


def test_every_widget_becomes_one_field(schema: FormSchema) -> None:
    names = [f.acro_name for f in schema.fields]
    assert names == [
        "first_name",
        "middle_name",
        "last_name",
        "aadhaar",
        "mobile",
        "pin_code",
        "email",
        "account_number",
        "office_use_ref",
        "applicant_signature",
        "migrant",
        "declaration_14_points",
    ]


@pytest.mark.parametrize(
    ("acro_name", "field_type"),
    [
        ("first_name", FieldType.NAME),
        ("aadhaar", FieldType.AADHAAR),
        ("mobile", FieldType.MOBILE),
        ("pin_code", FieldType.PIN),
        ("email", FieldType.EMAIL),
        ("account_number", FieldType.ACCOUNT_NUMBER),
        ("migrant", FieldType.RADIO),
        ("declaration_14_points", FieldType.CHECKBOX),
    ],
)
def test_field_types(schema: FormSchema, acro_name: str, field_type: FieldType) -> None:
    assert by_name(schema, acro_name).type is field_type


def test_limits_and_boxes_come_from_the_pdf(schema: FormSchema) -> None:
    aadhaar = by_name(schema, "aadhaar")
    assert aadhaar.max_length == 12
    assert aadhaar.label == "Aadhaar"
    assert aadhaar.bbox is not None
    assert (round(aadhaar.bbox.x0), round(aadhaar.bbox.y0)) == (150, 181)
    assert by_name(schema, "mobile").max_length == 10


def test_signature_and_office_use_are_skipped(schema: FormSchema) -> None:
    assert by_name(schema, "applicant_signature").skip_reason == "signature"
    assert by_name(schema, "office_use_ref").skip_reason == "office_use"
    fillable = {f.acro_name for f in schema.fillable_fields()}
    assert "applicant_signature" not in fillable
    assert "first_name" in fillable


def test_radio_group_is_one_field_with_two_options(schema: FormSchema) -> None:
    migrant = by_name(schema, "migrant")
    assert migrant.bbox is None
    assert [o.label for o in migrant.options] == ["Yes", "No"]
    assert all(o.bbox is not None for o in migrant.options)


def test_ids_are_unique_and_stable(schema: FormSchema) -> None:
    ids = [f.id for f in schema.fields]
    assert len(ids) == len(set(ids))
    again = parse_acroform(FILLABLE.read_bytes())
    assert again is not None
    assert [f.id for f in again.fields] == ids


@pytest.mark.parametrize(
    ("label", "name", "expected"),
    [
        ("Applicant's Aadhar No.", "x", FieldType.AADHAAR),
        ("PAN", "f1", FieldType.PAN),
        ("Date of Birth", "dob", FieldType.DATE),
        ("", "customer_ifsc_code", FieldType.IFSC),
        ("Father's name", "f2", FieldType.NAME),
        ("Remarks", "f3", FieldType.TEXT),
    ],
)
def test_type_inference_from_label_or_name(label: str, name: str, expected: FieldType) -> None:
    assert infer_field_type(label, name) is expected
