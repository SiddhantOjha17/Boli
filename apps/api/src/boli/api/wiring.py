"""Building the real services from settings. Used by the app at startup and by live tests."""

from __future__ import annotations

from pathlib import Path

from boli.adapters.llm.claude import ClaudeLLM
from boli.adapters.search.claude import ClaudeWebSearch
from boli.adapters.text.sarvam import SarvamText
from boli.adapters.tts.sarvam import SarvamTTS
from boli.config.languages import get_registry
from boli.config.settings import REPO_ROOT, MissingSettingError, Settings, get_settings
from boli.forms.fetch import PdfFetcher
from boli.forms.lookup import FormFinder
from boli.forms.reader import FormReader
from boli.forms.store import FormStore, load_schema_files
from boli.session.agents import LanguageAgents
from boli.session.engine import ConversationEngine, DirectoryPdfSource, Services
from boli.session.narration import NarrationCache
from boli.session.store import SessionStore

VAR_DIR = REPO_ROOT / "apps" / "api" / "var"
FORMS_DIR = REPO_ROOT / "fixtures" / "forms"


def missing_keys(settings: Settings | None = None) -> list[str]:
    """Names of the API keys that are not set (the app still starts; it just cannot talk to the
    speech and model services, and says so)."""
    settings = settings or get_settings()
    missing: list[str] = []
    for name in ("sarvam_api_key", "anthropic_api_key"):
        try:
            settings.require(name)
        except MissingSettingError:
            missing.append(name.upper())
    return missing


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
        tts=SarvamTTS(sarvam_key, settings.sarvam_base_url),
        finder=FormFinder(
            ClaudeWebSearch(anthropic_key, settings.claude_voice_model),
            claude,
            settings.claude_voice_model,
            PdfFetcher(),
        ),
    )


def build_engine(services: Services) -> ConversationEngine:
    return ConversationEngine(services)
