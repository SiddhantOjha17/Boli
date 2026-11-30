"""When the language model cannot be reached, a turn must not fail: the person is asked to say it
again and the conversation stays exactly where it was. The model here is real, with a key it
rejects (a genuine failure from the real service)."""

from __future__ import annotations

from pathlib import Path

import pytest

from sunke.adapters.llm.claude import ClaudeLLM
from sunke.adapters.text.sarvam import SarvamText
from sunke.config.languages import get_registry
from sunke.config.settings import REPO_ROOT
from sunke.forms.pdfio import content_hash
from sunke.forms.reader import FormReader
from sunke.forms.store import FormStore, load_schema_files
from sunke.session.agents import LanguageAgents
from sunke.session.engine import ConversationEngine, DirectoryPdfSource, Services
from sunke.session.narration import FieldBrief, NarrationCache, Phrases, brief_key, phrases_key
from sunke.session.state import Phase
from sunke.session.store import SessionStore

FORMS = REPO_ROOT / "fixtures" / "forms"


def make_phrases() -> Phrases:
    values: dict[str, str] = {}
    for name in Phrases.model_fields:
        values[name] = f"[{name}] {{value}} {{label}} {{items}}"
    return Phrases(**values)


@pytest.fixture
async def engine_and_services(tmp_path: Path) -> tuple[ConversationEngine, Services, str]:
    forms = FormStore()
    await forms.seed(load_schema_files(FORMS / "schemas"))
    form = await forms.get(content_hash((FORMS / "pmsby_enrolment_en.pdf").read_bytes()))
    assert form is not None
    keep = tuple(f for f in form.fillable_fields() if f.type.value in ("name", "text"))[:2]
    form = form.model_copy(update={"fields": keep})
    await forms.put(form)

    cache = NarrationCache()
    english = get_registry().get("en")
    cache.put(phrases_key(english.id), make_phrases().model_dump_json())
    for field in form.fields:
        brief = FieldBrief(
            label=f"label of {field.id}", explanation="", question=f"question for {field.id}"
        )
        cache.put(brief_key(form.id, field.id, english.id), brief.model_dump_json())

    services = Services(
        store=SessionStore(),
        agents=LanguageAgents("sk-ant-this-key-is-rejected", "claude-haiku-5-5", cache),
        llm=ClaudeLLM("sk-ant-this-key-is-rejected"),
        reader=FormReader(forms, None, "unused"),
        forms=forms,
        pdfs=DirectoryPdfSource(FORMS),
        text=SarvamText("unused", "http://127.0.0.1:9"),
        registry=get_registry(),
        routing_model="claude-haiku-5-5",
    )
    return ConversationEngine(services), services, form.id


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
