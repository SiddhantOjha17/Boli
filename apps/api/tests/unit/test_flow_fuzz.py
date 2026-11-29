"""Random sequences of conversation steps must never break the state machine's invariants."""

from __future__ import annotations

import contextlib
from collections.abc import Callable

from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, rule

from sunke.config.settings import REPO_ROOT
from sunke.forms.schema import FormSchema
from sunke.session import flow
from sunke.session.state import Phase, Session

FORM = FormSchema.model_validate_json(
    (REPO_ROOT / "fixtures/forms/schemas/pmjdy_account_opening_hi.schema.json").read_text()
)
FIELD_IDS = [f.id for f in FORM.fillable_fields()]


class Conversation(RuleBasedStateMachine):
    def __init__(self) -> None:
        super().__init__()
        self.session: Session = Session(user_language="hi")

    @initialize()
    def start(self) -> None:
        self.session = flow.start_collecting(Session(user_language="hi"), FORM)

    def _try(self, step: Callable[[], Session]) -> None:
        """Run a transition; only FlowError (an illegal move) is an acceptable failure."""
        with contextlib.suppress(flow.FlowError):
            self.session = step()

    @rule(value=st.text(min_size=1, max_size=20))
    def hear_a_value(self, value: str) -> None:
        if self.session.phase in (Phase.COLLECTING, Phase.CORRECTING):
            self._try(lambda: flow.set_candidate(self.session, value, value))

    @rule()
    def say_yes(self) -> None:
        if self.session.phase is Phase.CONFIRMING:
            self._try(lambda: flow.accept_candidate(self.session))

    @rule()
    def say_no(self) -> None:
        if self.session.phase is Phase.CONFIRMING:
            self._try(lambda: flow.reject_candidate(self.session))

    @rule()
    def skip(self) -> None:
        if self.session.phase in (Phase.COLLECTING, Phase.CORRECTING):
            self._try(lambda: flow.skip_field(self.session))

    @rule()
    def go_back(self) -> None:
        if self.session.phase in (Phase.COLLECTING, Phase.READBACK):
            self._try(lambda: flow.go_back(self.session))

    @rule()
    def fail_an_attempt(self) -> None:
        self._try(lambda: flow.note_failed_attempt(self.session))

    @rule(field_id=st.sampled_from(FIELD_IDS))
    def change_a_field(self, field_id: str) -> None:
        if self.session.phase is Phase.READBACK:
            self._try(lambda: flow.begin_correction(self.session, field_id))

    @invariant()
    def answers_belong_to_real_fields(self) -> None:
        assert set(self.session.answers) <= set(FIELD_IDS)
        assert not (set(self.session.answers) & self.session.skipped & {"never"})

    @invariant()
    def progress_is_in_range(self) -> None:
        done, total = flow.progress(self.session)
        assert 0 <= done <= total == len(FIELD_IDS)

    @invariant()
    def confirming_always_has_a_candidate_for_the_current_field(self) -> None:
        if self.session.phase is Phase.CONFIRMING:
            assert self.session.candidate is not None
            field = flow.current_field(self.session)
            assert field is not None
            assert self.session.candidate.field_id == field.id

    @invariant()
    def a_field_is_never_both_answered_and_skipped(self) -> None:
        assert not (set(self.session.answers) & set(self.session.skipped))

    @invariant()
    def collecting_has_a_current_field(self) -> None:
        if self.session.phase is Phase.COLLECTING:
            assert flow.current_field(self.session) is not None

    @invariant()
    def correcting_points_at_a_real_field(self) -> None:
        if self.session.phase is Phase.CORRECTING:
            assert self.session.correcting in FIELD_IDS

    @invariant()
    def readback_means_nothing_is_pending(self) -> None:
        if self.session.phase is Phase.READBACK:
            assert self.session.candidate is None


TestConversation = Conversation.TestCase
TestConversation.settings = settings(max_examples=150, stateful_step_count=60, deadline=None)
