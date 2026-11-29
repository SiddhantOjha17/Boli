"""The conversation state machine, exhaustively. Pure logic on a real form schema."""

from __future__ import annotations

import pytest

from sunke.config.settings import REPO_ROOT
from sunke.forms.field_types import FieldType
from sunke.forms.schema import FormField, FormSchema
from sunke.session import flow
from sunke.session.state import Phase, Session

FORMS = REPO_ROOT / "fixtures" / "forms"


def load(name: str) -> FormSchema:
    return FormSchema.model_validate_json((FORMS / "schemas" / f"{name}.schema.json").read_text())


@pytest.fixture(scope="module")
def form() -> FormSchema:
    return load("pmjdy_account_opening_hi")


@pytest.fixture
def session(form: FormSchema) -> Session:
    return flow.start_collecting(Session(user_language="hi"), form)


def answer_current(s: Session, value: str = "x") -> Session:
    return flow.accept_candidate(flow.set_candidate(s, value, value))


def test_a_new_session_starts_at_the_first_fillable_field(
    session: Session, form: FormSchema
) -> None:
    assert session.phase is Phase.COLLECTING
    assert flow.current_field(session) == form.fillable_fields()[0]
    assert flow.progress(session) == (0, len(form.fillable_fields()))


def test_a_form_with_nothing_to_fill_goes_straight_to_readback() -> None:
    empty = load("pmjdy_account_opening_hi").model_copy(update={"fields": ()})
    assert flow.start_collecting(Session(user_language="hi"), empty).phase is Phase.READBACK


def test_hearing_a_value_asks_for_confirmation_before_saving_it(session: Session) -> None:
    heard = flow.set_candidate(session, "रामपुर", "रामपुर")
    assert heard.phase is Phase.CONFIRMING
    assert heard.answers == {}
    assert heard.candidate is not None


def test_yes_saves_the_answer_and_moves_to_the_next_field(
    session: Session, form: FormSchema
) -> None:
    first, second = form.fillable_fields()[:2]
    after = answer_current(session, "शाखा")
    assert after.answers[first.id].value == "शाखा"
    assert after.phase is Phase.COLLECTING
    assert flow.current_field(after) == second


def test_no_asks_the_same_field_again(session: Session) -> None:
    field = flow.current_field(session)
    rejected = flow.reject_candidate(flow.set_candidate(session, "गलत", "गलत"))
    assert rejected.phase is Phase.COLLECTING
    assert rejected.candidate is None
    assert flow.current_field(rejected) == field
    assert rejected.answers == {}


def test_tick_box_answers_are_saved_without_a_confirmation_round(form: FormSchema) -> None:
    radio = FormField.model_validate(
        {
            "id": "r",
            "label": "Gender",
            "type": FieldType.RADIO,
            "page": 0,
            "bbox": None,
            "options": [
                {"label": "M", "value": "M", "bbox": {"x0": 1, "y0": 1, "x1": 5, "y1": 5}},
                {"label": "F", "value": "F", "bbox": {"x0": 6, "y0": 1, "x1": 9, "y1": 5}},
            ],
        }
    )
    only = form.model_copy(update={"fields": (radio,)})
    s = flow.start_collecting(Session(user_language="hi"), only)
    saved = flow.set_candidate(s, "F", "महिला")
    assert saved.answers["r"].value == "F"
    assert saved.phase is Phase.READBACK


def test_answering_every_field_reaches_the_readback(session: Session, form: FormSchema) -> None:
    for _ in form.fillable_fields():
        session = answer_current(session)
    assert session.phase is Phase.READBACK
    assert flow.progress(session) == (len(form.fillable_fields()),) * 2
    assert flow.unanswered_required(session) == ()
    assert all(a is not None for _, a in flow.readback_items(session))


def test_skipping_leaves_the_field_unanswered_and_moves_on(
    session: Session, form: FormSchema
) -> None:
    first = form.fillable_fields()[0]
    after = flow.skip_field(session)
    assert first.id in after.skipped
    assert first.id not in after.answers
    assert flow.current_field(after) == form.fillable_fields()[1]
    assert flow.progress(after)[0] == 1


def test_going_back_reopens_the_previous_answer(session: Session, form: FormSchema) -> None:
    first = form.fillable_fields()[0]
    s = answer_current(session, "एक")
    back = flow.go_back(s)
    assert flow.current_field(back) == first
    assert first.id not in back.answers
    assert back.phase is Phase.COLLECTING


def test_going_back_from_the_first_field_does_nothing(session: Session) -> None:
    assert flow.go_back(session).index == 0


def test_correcting_a_field_during_readback_returns_to_readback(
    session: Session, form: FormSchema
) -> None:
    fields = form.fillable_fields()
    for _ in fields:
        session = answer_current(session, "पुराना")
    target = fields[3]
    s = flow.begin_correction(session, target.id)
    assert s.phase is Phase.CORRECTING
    assert flow.current_field(s) == target
    s = flow.set_candidate(s, "नया", "नया")
    assert s.phase is Phase.CONFIRMING
    assert flow.current_field(s) == target  # still the corrected field, not the "next" one
    s = flow.accept_candidate(s)
    assert s.phase is Phase.READBACK
    assert s.answers[target.id].value == "नया"
    assert s.correcting is None


def test_rejecting_a_correction_asks_the_corrected_field_again(
    session: Session, form: FormSchema
) -> None:
    fields = form.fillable_fields()
    for _ in fields:
        session = answer_current(session)
    s = flow.begin_correction(session, fields[2].id)
    s = flow.reject_candidate(flow.set_candidate(s, "गलत", "गलत"))
    assert s.phase is Phase.CORRECTING
    assert flow.current_field(s) == fields[2]


def test_unknown_field_cannot_be_corrected(session: Session) -> None:
    with pytest.raises(flow.FlowError):
        flow.begin_correction(session, "nope")


def test_skipping_during_a_correction_removes_the_old_answer(
    session: Session, form: FormSchema
) -> None:
    fields = form.fillable_fields()
    for _ in fields:
        session = answer_current(session)
    s = flow.skip_field(flow.begin_correction(session, fields[1].id))
    assert s.phase is Phase.READBACK
    assert fields[1].id not in s.answers
    assert fields[1].id in s.skipped


def test_offer_to_skip_after_repeated_failures(session: Session) -> None:
    assert not flow.should_offer_skip(session)
    for _ in range(flow.MAX_RETRIES):
        session = flow.note_failed_attempt(session)
    assert flow.should_offer_skip(session)
    assert flow.should_offer_skip(answer_current(session)) is False  # a success resets it


def test_required_fields_left_blank_are_reported(session: Session, form: FormSchema) -> None:
    for _ in form.fillable_fields():
        session = flow.skip_field(session)
    missing = flow.unanswered_required(session)
    assert {f.id for f in missing} == {f.id for f in form.fillable_fields() if f.required}


def test_finish_marks_the_session_done(session: Session) -> None:
    assert flow.finish(session).phase is Phase.DONE


def test_transitions_never_mutate_the_old_session(session: Session) -> None:
    before = session.model_dump()
    answer_current(session)
    flow.skip_field(session)
    assert session.model_dump() == before


def test_sensitivity_and_confirmation_rules(form: FormSchema) -> None:
    by_type = {f.type: f for f in form.fillable_fields()}
    assert flow.expects_sensitive(by_type[FieldType.AADHAAR])
    assert not flow.expects_sensitive(by_type[FieldType.NAME])
    assert flow.needs_confirmation(by_type[FieldType.NAME])
