"""A fully offline conversation stack for tests that need a real engine without paid services.

Everything is real code (stores, flow, PDF rendering, the engine). The language model and speech
services are real clients pointed at nothing: the model has a key it rejects and speech goes to an
unreachable address, so any test that reaches them fails loudly, which is itself useful. The fixed
spoken lines and field introductions the engine needs are pre-filled in the narration cache, exactly
as a previous real session would have left them.
"""

from __future__ import annotations

from boli.adapters.llm.claude import ClaudeLLM
from boli.adapters.text.sarvam import SarvamText
from boli.adapters.tts.sarvam import SarvamTTS
from boli.config.languages import get_registry
from boli.config.settings import REPO_ROOT
from boli.forms.pdfio import content_hash
from boli.forms.reader import FormReader
from boli.forms.store import FormStore, load_schema_files
from boli.session.agents import LanguageAgents
from boli.session.engine import DirectoryPdfSource, Services
from boli.session.narration import FieldBrief, NarrationCache, Phrases, brief_key, phrases_key
from boli.session.store import SessionStore

FORMS = REPO_ROOT / "fixtures" / "forms"
PMSBY_ID = content_hash((FORMS / "pmsby_enrolment_en.pdf").read_bytes())
UNREACHABLE = "http://127.0.0.1:9"


_PLACEHOLDERS = {
    "confirm_value": " {value}",
    "readback_item": " {label} {value}",
    "readback_blank": " {label}",
    "skipped_notice": " {items}",
    "documents_intro": " {items}",
    "still_required": " {items}",
}


def make_phrases() -> Phrases:
    """Each line is its own name in brackets plus only the placeholders it must contain."""
    values = {name: f"[{name}]{_PLACEHOLDERS.get(name, '')}" for name in Phrases.model_fields}
    return Phrases(**values)


async def make_offline_services(*, keep_fields: int | None = None) -> Services:
    """Services for the English PMSBY form; `keep_fields` trims it to its first N fields."""
    forms = FormStore()
    await forms.seed(load_schema_files(FORMS / "schemas"))
    form = await forms.get(PMSBY_ID)
    assert form is not None
    if keep_fields is not None:
        keep = tuple(f for f in form.fields if f.fillable)[:keep_fields]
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

    return Services(
        store=SessionStore(),
        agents=LanguageAgents("sk-ant-this-key-is-rejected", "claude-haiku-5-5", cache),
        llm=ClaudeLLM("sk-ant-this-key-is-rejected"),
        reader=FormReader(forms, None, "unused"),
        forms=forms,
        pdfs=DirectoryPdfSource(FORMS),
        text=SarvamText("unused", UNREACHABLE),
        registry=get_registry(),
        routing_model="claude-haiku-5-5",
        tts=SarvamTTS("unused", UNREACHABLE),
    )
