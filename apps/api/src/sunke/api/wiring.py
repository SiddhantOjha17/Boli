"""Building the real services from settings. Used by the app at startup and by live tests."""

from __future__ import annotations

from pathlib import Path

from sunke.adapters.llm.claude import ClaudeLLM
from sunke.adapters.stt.factory import make_stt
from sunke.adapters.text.sarvam import SarvamText
from sunke.adapters.tts.sarvam import SarvamTTS
from sunke.config.languages import get_registry
from sunke.config.settings import REPO_ROOT, Settings, get_settings
from sunke.forms.reader import FormReader
from sunke.forms.store import FormStore, load_schema_files
from sunke.session.agents import LanguageAgents
from sunke.session.engine import ConversationEngine, DirectoryPdfSource, Services
from sunke.session.narration import NarrationCache
from sunke.session.store import SessionStore

VAR_DIR = REPO_ROOT / "apps" / "api" / "var"
FORMS_DIR = REPO_ROOT / "fixtures" / "forms"


async def build_services(settings: Settings | None = None, var_dir: Path = VAR_DIR) -> Services:
    settings = settings or get_settings()
    sarvam_key = settings.require("sarvam_api_key")
    anthropic_key = settings.require("anthropic_api_key")

    forms = FormStore(var_dir / "forms.sqlite")
    await forms.seed(load_schema_files(FORMS_DIR / "schemas"))
    claude = ClaudeLLM(anthropic_key)
    return Services(
        store=SessionStore(),
        agents=LanguageAgents(
            anthropic_key, settings.claude_voice_model, NarrationCache(var_dir / "narration.sqlite")
        ),
        llm=claude,
        reader=FormReader(forms, claude, settings.claude_vision_model),
        forms=forms,
        pdfs=DirectoryPdfSource(FORMS_DIR),
        text=SarvamText(sarvam_key, settings.sarvam_base_url),
        registry=get_registry(),
        routing_model=settings.claude_voice_model,
        stt=make_stt(settings),
        tts=SarvamTTS(sarvam_key, settings.sarvam_base_url),
    )


def build_engine(services: Services) -> ConversationEngine:
    return ConversationEngine(services)
