"""Fixtures for the live suite: real clients, real keys from .env.

If a key is missing the test is skipped with a clear reason (not failed, not faked).
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from sunke.adapters.llm.claude import ClaudeLLM
from sunke.adapters.stt.sarvam import SarvamSTT
from sunke.adapters.stt.wispr import WisprSTT
from sunke.adapters.text.sarvam import SarvamText
from sunke.adapters.tts.sarvam import SarvamTTS
from sunke.config.settings import MissingSettingError, Settings, get_settings


def _require(settings: Settings, name: str) -> str:
    try:
        return settings.require(name)  # pyright: ignore[reportArgumentType]
    except MissingSettingError as exc:
        pytest.skip(str(exc))


@pytest.fixture
async def sarvam_stt() -> AsyncIterator[SarvamSTT]:
    settings = get_settings()
    stt = SarvamSTT(_require(settings, "sarvam_api_key"), settings.sarvam_base_url)
    yield stt
    await stt.aclose()


@pytest.fixture
async def sarvam_tts() -> AsyncIterator[SarvamTTS]:
    settings = get_settings()
    tts = SarvamTTS(_require(settings, "sarvam_api_key"), settings.sarvam_base_url)
    yield tts
    await tts.aclose()


@pytest.fixture
async def wispr_stt() -> AsyncIterator[WisprSTT]:
    settings = get_settings()
    stt = WisprSTT(_require(settings, "wispr_api_key"), settings.wispr_base_url)
    yield stt
    await stt.aclose()


@pytest.fixture
async def sarvam_text() -> AsyncIterator[SarvamText]:
    settings = get_settings()
    text = SarvamText(_require(settings, "sarvam_api_key"), settings.sarvam_base_url)
    yield text
    await text.aclose()


@pytest.fixture
def claude() -> ClaudeLLM:
    return ClaudeLLM(_require(get_settings(), "anthropic_api_key"))


# ---- the full conversation stack, for engine tests -------------------------------------------

import httpx2  # noqa: E402

from sunke.adapters.text.sarvam import SarvamText as _SarvamText  # noqa: E402
from sunke.config.languages import get_registry  # noqa: E402
from sunke.config.settings import REPO_ROOT  # noqa: E402
from sunke.forms.reader import FormReader  # noqa: E402
from sunke.forms.store import FormStore, load_schema_files  # noqa: E402
from sunke.privacy import Redactor  # noqa: E402
from sunke.session.agents import LanguageAgents  # noqa: E402
from sunke.session.engine import ConversationEngine, DirectoryPdfSource, Services  # noqa: E402
from sunke.session.narration import NarrationCache  # noqa: E402
from sunke.session.store import SessionStore  # noqa: E402

VAR = REPO_ROOT / "apps" / "api" / "var"


class WireRecorder:
    """Records every request body sent to Anthropic during a test, so tests can assert that no
    sensitive value ever left. It observes real traffic; it does not replace the network."""

    def __init__(self) -> None:
        self.bodies: list[str] = []

    async def __call__(self, request: httpx2.Request) -> None:
        self.bodies.append((await request.aread()).decode("utf-8", errors="replace"))

    def everything(self) -> str:
        return "\n".join(self.bodies)


@pytest.fixture
def wire() -> WireRecorder:
    return WireRecorder()


@pytest.fixture
async def stack(wire: WireRecorder) -> AsyncIterator[tuple[ConversationEngine, Services]]:
    settings = get_settings()
    sarvam_key = _require(settings, "sarvam_api_key")
    anthropic_key = _require(settings, "anthropic_api_key")

    http = httpx2.AsyncClient(event_hooks={"request": [wire]}, timeout=120)
    forms = FormStore()
    await forms.seed(load_schema_files(REPO_ROOT / "fixtures" / "forms" / "schemas"))
    claude = ClaudeLLM(anthropic_key)
    text = _SarvamText(sarvam_key, settings.sarvam_base_url)
    stt = SarvamSTT(sarvam_key, settings.sarvam_base_url)
    tts = SarvamTTS(sarvam_key, settings.sarvam_base_url)
    hider = Redactor()
    services = Services(
        store=SessionStore(hider=hider),
        agents=LanguageAgents(
            anthropic_key,
            settings.claude_voice_model,
            NarrationCache(VAR / "test-narration.sqlite"),
            hider=hider,
            http_client=http,
        ),
        llm=claude,
        reader=FormReader(forms, claude, settings.claude_vision_model),
        forms=forms,
        pdfs=DirectoryPdfSource(REPO_ROOT / "fixtures" / "forms"),
        text=text,
        registry=get_registry(),
        routing_model=settings.claude_voice_model,
        stt=stt,
        tts=tts,
    )
    yield ConversationEngine(services), services
    await http.aclose()
    await text.aclose()
    await stt.aclose()
    await tts.aclose()
