"""When the language model cannot be reached, a turn must not fail: the person is asked to say it
again and the conversation stays exactly where it was. The model here is real, with a key it
rejects (a genuine failure from the real service)."""

from __future__ import annotations

import dataclasses

import pytest

from boli.session.engine import ConversationEngine, Services
from boli.session.state import Phase
from tests.integration.conftest import PMSBY_ID, make_offline_services


@pytest.fixture
async def engine_and_services() -> tuple[ConversationEngine, Services, str]:
    services = dataclasses.replace(await make_offline_services(keep_fields=2), tts=None)
    return ConversationEngine(services), services, PMSBY_ID


async def test_a_model_failure_asks_the_person_to_repeat_and_keeps_the_place(
    engine_and_services: tuple[ConversationEngine, Services, str],
) -> None:
    engine, services, form_id = engine_and_services
    session, _ = await engine.start("en")
    first = await engine.choose_form(session.id, form_id)
    assert first.phase is Phase.COLLECTING

    again = await engine.say(session.id, "My name is Ram Kumar")  # the model call fails (401)
    assert again.lines[0].startswith("[not_understood]")
    assert again.phase is Phase.COLLECTING
    assert again.field_id == first.field_id
    assert services.store.get(session.id).answers == {}


async def test_repeated_model_failures_eventually_offer_to_skip(
    engine_and_services: tuple[ConversationEngine, Services, str],
) -> None:
    engine, _, form_id = engine_and_services
    session, _ = await engine.start("en")
    await engine.choose_form(session.id, form_id)
    last = None
    for _ in range(3):
        last = await engine.say(session.id, "something")
    assert last is not None
    assert any(line.startswith("[offer_skip]") for line in last.lines)


async def test_a_routing_failure_asks_again_instead_of_failing(
    engine_and_services: tuple[ConversationEngine, Services, str],
) -> None:
    engine, _, _ = engine_and_services
    session, _ = await engine.start("en")
    reply = await engine.route_need(session.id, "I want accident insurance")  # model call fails
    assert reply.lines[0].startswith("[not_understood]")
    assert reply.phase is Phase.CHOOSING_FORM
    spoken = await engine.say(session.id, "I want accident insurance")
    assert spoken.lines[0].startswith("[not_understood]")
    assert spoken.phase is Phase.CHOOSING_FORM
