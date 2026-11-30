"""Changing an answer from the review screen (offline: real engine, real flow)."""

from __future__ import annotations

import dataclasses

import pytest

from boli.session import flow
from boli.session.engine import ConversationEngine, Services
from boli.session.state import Phase
from tests.integration.conftest import PMSBY_ID, make_offline_services


@pytest.fixture
async def stack() -> tuple[ConversationEngine, Services]:
    services = dataclasses.replace(await make_offline_services(keep_fields=4), tts=None)
    return ConversationEngine(services), services


async def reach_review(engine: ConversationEngine, services: Services) -> str:
    session, _ = await engine.start("en")
    await engine.choose_form(session.id, PMSBY_ID)
    state = services.store.get(session.id)
    for _ in flow.fillable(state):
        state = flow.skip_field(state)
    services.store.put(state)
    assert state.phase is Phase.READBACK
    return session.id


async def test_a_field_can_be_changed_from_the_review(
    stack: tuple[ConversationEngine, Services],
) -> None:
    engine, services = stack
    session_id = await reach_review(engine, services)
    target = flow.fillable(services.store.get(session_id))[2]
    reply = await engine.change_field(session_id, target.id)
    assert reply.phase is Phase.CORRECTING
    assert reply.field_id == target.id
    assert reply.lines[-1].startswith("question for")


async def test_changing_is_refused_while_still_answering(
    stack: tuple[ConversationEngine, Services],
) -> None:
    engine, services = stack
    session, _ = await engine.start("en")
    await engine.choose_form(session.id, PMSBY_ID)
    target = flow.fillable(services.store.get(session.id))[0]
    with pytest.raises(flow.FlowError, match="reviewing"):
        await engine.change_field(session.id, target.id)


async def test_changing_an_unknown_field_is_refused(
    stack: tuple[ConversationEngine, Services],
) -> None:
    engine, services = stack
    session_id = await reach_review(engine, services)
    with pytest.raises(flow.FlowError):
        await engine.change_field(session_id, "no-such-field")


async def test_the_layout_follows_the_review_and_correction(
    stack: tuple[ConversationEngine, Services],
) -> None:
    engine, services = stack
    session_id = await reach_review(engine, services)
    before = await engine.layout(session_id)
    assert before.current is None
    target = flow.fillable(services.store.get(session_id))[1]
    await engine.change_field(session_id, target.id)
    after = await engine.layout(session_id)
    assert after.current == target.id
