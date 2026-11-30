"""A form that is not in the library: Boli searches the web, downloads the official PDF, reads it
and starts asking. Real Claude search and vision, real downloads. Run with `make test-live`
(costs a few Claude calls; no Sarvam credits are used because speech is off)."""

from __future__ import annotations

import pytest

from boli.session.engine import ConversationEngine, Services
from boli.session.state import Phase


@pytest.mark.live
async def test_a_form_missing_from_the_library_is_found_online_and_filled(
    stack: tuple[ConversationEngine, Services],
) -> None:
    engine, services = stack
    session, _ = await engine.start("en", speak=False)

    reply = await engine.route_need(
        session.id,
        "I want to join the Atal Pension Yojana, I need the registration form",
        speak=False,
    )

    assert reply.phase is Phase.COLLECTING, reply.lines
    assert reply.field_id
    assert reply.progress[1] > 3
    assert reply.form_title
    assert "{source}" not in " ".join(reply.lines)  # the real website name was filled in
    # it is cached by its content (reading the same PDF again is free), but the curated library
    # is unchanged
    found = services.store.get(session.id).form
    assert found is not None
    assert await services.forms.get(found.id) is not None
    assert found.id not in {f.id for f in await services.forms.library()}
    # and the whole page is available for the viewer
    layout = await engine.layout(session.id)
    assert layout.current == reply.field_id
    assert len(layout.fields) > 5
    assert len(await engine.page_image(session.id, 0, 900)) > 5000


@pytest.mark.live
async def test_a_request_that_matches_nothing_online_asks_for_an_upload(
    stack: tuple[ConversationEngine, Services],
) -> None:
    engine, _ = stack
    session, _ = await engine.start("en", speak=False)

    reply = await engine.route_need(
        session.id,
        "I want the official form for registering my pet dragon with the Ministry of Dragons",
        speak=False,
    )

    assert reply.phase is Phase.CHOOSING_FORM
    assert reply.lines
    assert reply.field_id is None  # nothing was started
