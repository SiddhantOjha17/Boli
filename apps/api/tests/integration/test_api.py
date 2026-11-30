"""The HTTP API. Offline here: real routes, real stores and real validation, with service clients
that cannot reach the network (placeholder keys), so only paths that fail or answer before any
external call are exercised. The full flow over HTTP is in tests/live/test_api_live.py."""

from __future__ import annotations

import io
import wave
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from sunke.adapters.llm.claude import ClaudeLLM
from sunke.adapters.stt.sarvam import SarvamSTT
from sunke.adapters.text.sarvam import SarvamText
from sunke.adapters.tts.sarvam import SarvamTTS
from sunke.api.app import create_app
from sunke.config.languages import get_registry
from sunke.config.settings import REPO_ROOT
from sunke.forms.reader import FormReader
from sunke.forms.store import FormStore, load_schema_files
from sunke.session.agents import LanguageAgents
from sunke.session.engine import DirectoryPdfSource, Services
from sunke.session.narration import NarrationCache
from sunke.session.store import SessionStore
from tests.helpers import make_wav

FORMS = REPO_ROOT / "fixtures" / "forms"
UNREACHABLE = "http://127.0.0.1:9"


@pytest.fixture
def client() -> Iterator[TestClient]:
    import asyncio

    forms = FormStore()
    asyncio.run(forms.seed(load_schema_files(FORMS / "schemas")))
    claude = ClaudeLLM("placeholder-key")
    services = Services(
        store=SessionStore(),
        agents=LanguageAgents("placeholder-key", "claude-haiku-5-5", NarrationCache()),
        llm=claude,
        reader=FormReader(forms, None, "unused"),
        forms=forms,
        pdfs=DirectoryPdfSource(FORMS),
        text=SarvamText("placeholder-key", UNREACHABLE),
        registry=get_registry(),
        routing_model="claude-haiku-5-5",
        stt=SarvamSTT("placeholder-key", UNREACHABLE),
        tts=SarvamTTS("placeholder-key", UNREACHABLE),
    )
    with TestClient(create_app(services)) as c:
        yield c


def test_health_and_languages(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    languages = {item["id"]: item for item in client.get("/languages").json()}
    assert languages["hi"]["name"] == "हिन्दी"
    assert "ur" not in languages


def test_library_lists_the_seeded_forms(client: TestClient) -> None:
    forms = client.get("/library").json()
    assert len(forms) == 6
    assert {f["language"] for f in forms} == {"hi", "en", "ta"}
    assert all(f["id"] and f["title"] and f["purpose"] for f in forms)


def test_unknown_language_is_a_422(client: TestClient) -> None:
    response = client.post("/sessions", json={"language": "xx"})
    assert response.status_code == 422
    assert "xx" in response.json()["detail"]


def test_unknown_session_is_a_404_on_every_route(client: TestClient) -> None:
    ghost = "0" * 32
    assert client.post(f"/sessions/{ghost}/say", json={"text": "hi"}).status_code == 404
    assert client.post(f"/sessions/{ghost}/need", json={"text": "loan"}).status_code == 404
    assert client.post(f"/sessions/{ghost}/form", json={"form_id": "x"}).status_code == 404
    wav = make_wav(0.5)
    hear = client.post(
        f"/sessions/{ghost}/hear", content=wav, headers={"Content-Type": "audio/wav"}
    )
    assert hear.status_code == 404


def test_view_of_an_unknown_session_is_a_404(client: TestClient) -> None:
    response = client.get(f"/sessions/{'0' * 32}/view", params={"field_id": "x"})
    assert response.status_code == 404


def test_deleting_a_session_is_always_204_and_idempotent(client: TestClient) -> None:
    assert client.delete(f"/sessions/{'0' * 32}").status_code == 204
    assert client.delete(f"/sessions/{'0' * 32}").status_code == 204


def test_empty_text_is_rejected_by_validation(client: TestClient) -> None:
    assert client.post(f"/sessions/{'0' * 32}/say", json={"text": ""}).status_code == 422


def test_bad_audio_is_a_400_before_anything_else(client: TestClient) -> None:
    ghost = "0" * 32
    headers = {"Content-Type": "audio/wav"}
    not_wav = client.post(f"/sessions/{ghost}/hear", content=b"not audio", headers=headers)
    assert not_wav.status_code == 400
    wrong_rate = client.post(
        f"/sessions/{ghost}/hear", content=make_wav(0.5, rate=44_100), headers=headers
    )
    assert wrong_rate.status_code == 400
    assert "sample rate" in wrong_rate.json()["detail"]


def test_oversized_audio_is_a_413(client: TestClient) -> None:
    big = io.BytesIO()
    with wave.open(big, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16_000)
        w.writeframes(bytes(2 * 1024 * 1024 + 10))
    response = client.post(
        f"/sessions/{'0' * 32}/hear", content=big.getvalue(), headers={"Content-Type": "audio/wav"}
    )
    assert response.status_code == 413


def test_openapi_document_describes_the_reply(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    reply = spec["components"]["schemas"]["ReplyOut"]
    assert {"lines", "audio_base64", "phase", "items", "pdf_base64"} <= set(reply["properties"])
