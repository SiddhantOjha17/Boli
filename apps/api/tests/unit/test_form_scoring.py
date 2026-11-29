import pytest

from sunke.evaluation.forms import ExpectedField, ExpectedForm, score_form
from sunke.forms.field_types import FieldType
from sunke.forms.schema import BBox, FormField, FormSchema, PageInfo, SkipReason


def make_schema(*fields: FormField) -> FormSchema:
    return FormSchema(
        id="x",
        title="t",
        purpose="p",
        language="en",
        source="vision",
        pages=(PageInfo(width=600, height=800),),
        fields=fields,
    )


def field(
    fid: str,
    label: str,
    ftype: FieldType,
    box: tuple[float, float, float, float],
    skip_reason: SkipReason | None = None,
) -> FormField:
    return FormField(
        id=fid,
        label=label,
        type=ftype,
        page=0,
        bbox=BBox(x0=box[0], y0=box[1], x1=box[2], y1=box[3]),
        skip_reason=skip_reason,
    )


EXPECTED = ExpectedForm(
    form="x.pdf",
    fields=[
        ExpectedField(label="Name", type=["name"], at=(150, 110)),
        ExpectedField(label="Mobile", type=["mobile"], at=(150, 140)),
    ],
)


def test_perfect_extraction_scores_one() -> None:
    schema = make_schema(
        field("a", "Name", FieldType.NAME, (100, 100, 300, 120)),
        field("b", "Mobile", FieldType.MOBILE, (100, 130, 300, 150)),
    )
    score = score_form(schema, EXPECTED)
    assert score.position_recall == 1.0
    assert score.type_accuracy == 1.0
    assert score.mean_label_similarity == 1.0
    assert score.misses() == []


def test_missing_field_and_wrong_type_are_reported() -> None:
    schema = make_schema(field("a", "Name", FieldType.TEXT, (100, 100, 300, 120)))
    score = score_form(schema, EXPECTED)
    assert score.position_recall == 0.5
    assert score.type_accuracy == 0.0
    assert len(score.misses()) == 2
    assert any("wrong type" in m for m in score.misses())
    assert any("not found" in m for m in score.misses())


def test_skipped_fields_never_count_as_found() -> None:
    schema = make_schema(
        field("a", "Name", FieldType.NAME, (100, 100, 300, 120), skip_reason="office_use"),
    )
    assert score_form(schema, EXPECTED).position_recall == 0.0


def test_tightest_box_wins_over_an_enclosing_one() -> None:
    schema = make_schema(
        field("big", "Everything", FieldType.TEXT, (0, 0, 600, 800)),
        field("a", "Name", FieldType.NAME, (100, 100, 300, 120)),
    )
    result = score_form(schema, EXPECTED).results[0]
    assert result.found is not None
    assert result.found.id == "a"


def test_point_tolerance_allows_a_near_miss() -> None:
    schema = make_schema(field("a", "Name", FieldType.NAME, (152, 100, 300, 120)))
    assert score_form(schema, EXPECTED).results[0].found is not None  # point x=150, box x0=152


def test_label_similarity_is_partial_for_a_different_label() -> None:
    schema = make_schema(field("a", "Names", FieldType.NAME, (100, 100, 300, 120)))
    similarity = score_form(schema, EXPECTED).results[0].label_similarity
    assert 0.0 < similarity < 1.0


def test_no_expected_fields_is_rejected_by_division() -> None:
    with pytest.raises(ZeroDivisionError):
        _ = score_form(make_schema(), ExpectedForm(form="x", fields=[])).position_recall
