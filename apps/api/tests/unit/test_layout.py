"""Layout: where fields sit on the page and how far along the person is. Pure logic on a real
form schema."""

from boli.config.settings import REPO_ROOT
from boli.forms.schema import FormSchema
from boli.session import flow
from boli.session.layout import build_layout
from boli.session.narration import FieldBrief
from boli.session.state import Session

FORM = FormSchema.model_validate_json(
    (REPO_ROOT / "fixtures/forms/schemas/pmsby_enrolment_en.schema.json").read_text()
)
BRIEFS = {
    f.id: FieldBrief(label=f"T:{f.id}", explanation="", question="?")
    for f in FORM.fillable_fields()
}


def started() -> Session:
    return flow.start_collecting(Session(user_language="en"), FORM)


def statuses(session: Session) -> dict[str, str]:
    return {f.id: f.status for f in build_layout(session, BRIEFS).fields}


def test_a_new_form_has_one_current_field_and_the_rest_waiting() -> None:
    layout = build_layout(started(), BRIEFS)
    by_status: dict[str, int] = {}
    for f in layout.fields:
        by_status[f.status] = by_status.get(f.status, 0) + 1
    assert by_status["current"] == 1
    assert by_status["todo"] == len(FORM.fillable_fields()) - 1
    assert by_status["office"] == len(FORM.fields) - len(FORM.fillable_fields())
    assert layout.current == FORM.fillable_fields()[0].id


def test_answered_skipped_and_current_are_told_apart() -> None:
    s = started()
    first, second, third = FORM.fillable_fields()[:3]
    s = flow.accept_candidate(flow.set_candidate(s, "v", "what I said"))  # first answered
    s = flow.skip_field(s)  # second skipped
    result = statuses(s)
    assert result[first.id] == "answered"
    assert result[second.id] == "skipped"
    assert result[third.id] == "current"


def test_the_answer_text_is_carried_for_the_so_far_list() -> None:
    s = flow.accept_candidate(flow.set_candidate(started(), "v", "what I said"))
    fields = {f.id: f for f in build_layout(s, BRIEFS).fields}
    assert fields[FORM.fillable_fields()[0].id].answer == "what I said"
    assert fields[FORM.fillable_fields()[1].id].answer is None


def test_titles_come_from_the_briefs_in_the_persons_language() -> None:
    fields = {f.id: f for f in build_layout(started(), BRIEFS).fields}
    assert fields[FORM.fillable_fields()[0].id].title.startswith("T:")


def test_boxes_are_normalised_to_the_page() -> None:
    for field in build_layout(started(), BRIEFS).fields:
        for box in field.boxes:
            assert 0 <= box.x <= 1
            assert 0 <= box.y <= 1
            assert 0 < box.w <= 1
            assert 0 < box.h <= 1


def test_a_correction_marks_the_corrected_field_current() -> None:
    s = started()
    for _ in FORM.fillable_fields():
        s = flow.skip_field(s)
    target = FORM.fillable_fields()[4]
    s = flow.begin_correction(s, target.id)
    assert statuses(s)[target.id] == "current"


def test_a_row_of_character_boxes_says_how_many_cells_it_has() -> None:
    layout = build_layout(started(), BRIEFS)
    by_id = {f.id: f for f in layout.fields}
    for field in FORM.fillable_fields():
        assert by_id[field.id].comb == field.comb
    assert any(f.comb for f in layout.fields)  # the PMSBY account number is boxed
