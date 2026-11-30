"""The conversation as a state machine. Pure functions: no I/O, no LLM, fully testable.

The state machine decides WHAT happens next (which field, when to confirm, when to read back).
Language models only help to understand what was said and to phrase lines; they never move the
conversation along on their own.
"""

from __future__ import annotations

from sunke.forms.field_types import FieldType, is_sensitive
from sunke.forms.schema import FormField, FormSchema
from sunke.session.state import Answer, Candidate, Phase, Session

MAX_RETRIES = 3  # after this many failed attempts at one field, offer to skip it


class FlowError(RuntimeError):
    """An illegal transition (a bug in the caller, not a user error)."""


def fillable(session: Session) -> tuple[FormField, ...]:
    if session.form is None:
        raise FlowError("no form chosen yet")
    return session.form.fillable_fields()


def current_field(session: Session) -> FormField | None:
    """The field being asked (or re-asked during a correction), if any."""
    fields = fillable(session)
    if session.correcting is not None and session.phase in (Phase.CORRECTING, Phase.CONFIRMING):
        return next(f for f in fields if f.id == session.correcting)
    if session.phase in (Phase.COLLECTING, Phase.CONFIRMING) and session.index < len(fields):
        return fields[session.index]
    return None


def start_collecting(session: Session, form: FormSchema) -> Session:
    first_phase = Phase.COLLECTING if form.fillable_fields() else Phase.READBACK
    return session.model_copy(
        update={
            "form": form,
            "phase": first_phase,
            "index": 0,
            "answers": {},
            "skipped": frozenset(),
            "candidate": None,
            "correcting": None,
            "retries": 0,
        }
    ).touch()


def needs_confirmation(field: FormField) -> bool:
    """Tick-box answers are not repeated back one by one (the read-back covers them); everything
    typed or spoken freely is."""
    return field.type not in (FieldType.RADIO, FieldType.SELECT, FieldType.CHECKBOX)


def expects_sensitive(field: FormField) -> bool:
    return is_sensitive(field.type)


def _next_index(session: Session, after: int) -> int:
    """The next field after `after` that has no answer and was not skipped."""
    fields = fillable(session)
    for i in range(after + 1, len(fields)):
        if fields[i].id not in session.answers and fields[i].id not in session.skipped:
            return i
    return len(fields)


def _advance(session: Session) -> Session:
    nxt = _next_index(session, session.index)
    if nxt >= len(fillable(session)):
        return session.model_copy(
            update={"phase": Phase.READBACK, "index": nxt, "candidate": None, "retries": 0}
        ).touch()
    return session.model_copy(
        update={"phase": Phase.COLLECTING, "index": nxt, "candidate": None, "retries": 0}
    ).touch()


def set_candidate(session: Session, value: str, heard: str, *, confirm: bool = True) -> Session:
    """A value was heard and passed validation. Ask for confirmation, or accept straight away
    for tick-box fields."""
    field = current_field(session)
    if field is None:
        raise FlowError("no current field")
    candidate = Candidate(field_id=field.id, value=value, heard=heard)
    staged = session.model_copy(update={"candidate": candidate, "retries": 0}).touch()
    if not confirm or not needs_confirmation(field):
        return accept_candidate(staged.model_copy(update={"phase": Phase.CONFIRMING}))
    return staged.model_copy(update={"phase": Phase.CONFIRMING})


def accept_candidate(session: Session) -> Session:
    candidate = session.candidate
    if candidate is None:
        raise FlowError("nothing to accept")
    answers = {
        **session.answers,
        candidate.field_id: Answer(value=candidate.value, heard=candidate.heard),
    }
    skipped = session.skipped - {candidate.field_id}
    updated = session.model_copy(update={"answers": answers, "skipped": skipped, "candidate": None})
    if updated.correcting is not None:
        return updated.model_copy(update={"phase": Phase.READBACK, "correcting": None}).touch()
    return _advance(updated)


def reject_candidate(session: Session) -> Session:
    """'No, that is wrong': ask the same field again."""
    phase = Phase.CORRECTING if session.correcting else Phase.COLLECTING
    return session.model_copy(update={"candidate": None, "phase": phase}).touch()


def note_failed_attempt(session: Session) -> Session:
    return session.model_copy(update={"retries": session.retries + 1}).touch()


def should_offer_skip(session: Session) -> bool:
    return session.retries >= MAX_RETRIES


def skip_field(session: Session) -> Session:
    field = current_field(session)
    if field is None:
        raise FlowError("no current field")
    updated = session.model_copy(
        update={"skipped": session.skipped | {field.id}, "candidate": None}
    )
    if updated.correcting is not None:
        answers = {k: v for k, v in updated.answers.items() if k != field.id}
        return updated.model_copy(
            update={"phase": Phase.READBACK, "correcting": None, "answers": answers}
        ).touch()
    return _advance(updated)


def go_back(session: Session) -> Session:
    """Return to the previous field (answered or skipped) and ask it again."""
    fields = fillable(session)
    i = min(session.index, len(fields)) - 1
    if i < 0:
        return session.touch()
    target = fields[i]
    answers = {k: v for k, v in session.answers.items() if k != target.id}
    return session.model_copy(
        update={
            "phase": Phase.COLLECTING,
            "index": i,
            "answers": answers,
            "skipped": session.skipped - {target.id},
            "candidate": None,
            "retries": 0,
        }
    ).touch()


def begin_correction(session: Session, field_id: str) -> Session:
    """From the read-back: ask one field again."""
    if all(f.id != field_id for f in fillable(session)):
        raise FlowError(f"unknown field {field_id}")
    return session.model_copy(
        update={"phase": Phase.CORRECTING, "correcting": field_id, "candidate": None, "retries": 0}
    ).touch()


def finish(session: Session) -> Session:
    return session.model_copy(update={"phase": Phase.DONE}).touch()


def unanswered_required(session: Session) -> tuple[FormField, ...]:
    return tuple(f for f in fillable(session) if f.required and f.id not in session.answers)


def readback_items(session: Session) -> tuple[tuple[FormField, Answer | None], ...]:
    """Every fillable field in form order with its answer (None if unanswered)."""
    return tuple((f, session.answers.get(f.id)) for f in fillable(session))


def progress(session: Session) -> tuple[int, int]:
    """(answered or skipped, total) for a progress indicator."""
    fields = fillable(session)
    done = sum(1 for f in fields if f.id in session.answers or f.id in session.skipped)
    return done, len(fields)
