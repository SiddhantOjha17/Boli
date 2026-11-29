import time

import pytest

from sunke.config.settings import REPO_ROOT
from sunke.forms.schema import FormSchema
from sunke.privacy import REDACTED, Redactor
from sunke.session import flow
from sunke.session.state import Session
from sunke.session.store import SessionStore, UnknownSessionError

FORM = FormSchema.model_validate_json(
    (REPO_ROOT / "fixtures/forms/schemas/ujjwala_kyc_v5_en.schema.json").read_text()
)


def aadhaar_field_index() -> int:
    return next(i for i, f in enumerate(FORM.fillable_fields()) if f.type.value == "aadhaar")


def at_aadhaar(session: Session) -> Session:
    return flow.start_collecting(session, FORM).model_copy(update={"index": aadhaar_field_index()})


def test_create_get_put_round_trip() -> None:
    store = SessionStore(hider=Redactor())
    session = store.create("ta")
    assert store.get(session.id).user_language == "ta"
    updated = flow.start_collecting(session, FORM)
    store.put(updated)
    assert store.get(session.id).form == FORM


def test_unknown_session_is_an_error() -> None:
    with pytest.raises(UnknownSessionError):
        SessionStore(hider=Redactor()).get("nope")


def test_put_of_a_wiped_session_is_an_error() -> None:
    store = SessionStore(hider=Redactor())
    session = store.create("hi")
    store.wipe(session.id)
    with pytest.raises(UnknownSessionError):
        store.put(session)


def test_sessions_expire() -> None:
    store = SessionStore(ttl_seconds=0.05, hider=Redactor())
    session = store.create("hi")
    time.sleep(0.1)
    with pytest.raises(UnknownSessionError):
        store.get(session.id)
    assert len(store) == 0


def test_purge_removes_only_stale_sessions() -> None:
    store = SessionStore(ttl_seconds=0.05, hider=Redactor())
    old = store.create("hi")
    time.sleep(0.1)
    fresh = store.create("hi")
    assert store.purge_expired() == 1
    assert len(store) == 1
    assert store.get(fresh.id).id == fresh.id
    with pytest.raises(UnknownSessionError):
        store.get(old.id)


def test_sensitive_answers_are_registered_with_the_redactor_and_forgotten_on_wipe() -> None:
    hider = Redactor()
    store = SessionStore(hider=hider)
    session = at_aadhaar(store.create("hi"))
    store.put(session)
    staged = flow.set_candidate(session, "234567890124", "२३४५ ६७८९ ०१२४")
    store.put(staged)
    assert hider.redact("number 234567890124") == f"number {REDACTED}"
    store.wipe(session.id)
    # the registered value is forgotten (the pattern rule still hides 12-digit numbers)
    assert "234567890124" not in hider._values  # pyright: ignore[reportPrivateUsage]


def test_non_sensitive_answers_are_not_registered() -> None:
    hider = Redactor()
    store = SessionStore(hider=hider)
    session = flow.start_collecting(store.create("hi"), FORM)
    store.put(session)
    store.put(flow.set_candidate(session, "Ram", "Ram"))
    assert hider.redact("name Ram") == "name Ram"


def test_wipe_is_idempotent_and_silent_for_unknown_ids() -> None:
    store = SessionStore(hider=Redactor())
    store.wipe("never-existed")
    session = store.create("hi")
    store.wipe(session.id)
    store.wipe(session.id)
    assert len(store) == 0
