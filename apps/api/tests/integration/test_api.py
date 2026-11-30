"""The HTTP API. Offline here: real routes, real stores and real validation, with service clients
that cannot reach the network (placeholder keys), so only paths that fail or answer before any
external call are exercised. The full flow over HTTP is in tests/live/test_api_live.py."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from boli.api.app import create_app
from tests.integration.conftest import PMSBY_ID, make_offline_services


@pytest.fixture
def client() -> Iterator[TestClient]:
    services = asyncio.run(make_offline_services())
    with TestClient(create_app(services)) as c:
        yield c


def test_health_and_languages(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok", "keys_set": True, "missing_keys": []}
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


def test_layout_and_pages_of_an_unknown_session_are_404(client: TestClient) -> None:
    ghost = "0" * 32
    assert client.get(f"/sessions/{ghost}/layout").status_code == 404
    assert client.get(f"/sessions/{ghost}/pages/0.png").status_code == 404


def test_speech_is_only_attempted_when_asked_for(client: TestClient) -> None:
    """Speech output is real but unreachable here: asking for it fails with a clean 502, and
    asking for none succeeds. That is exactly what the speak flag is for (it saves credits)."""
    loud = client.post("/sessions", json={"language": "en"})
    assert loud.status_code == 502
    assert "sarvam" in loud.json()["detail"]
    quiet = client.post("/sessions", json={"language": "en", "speak": False})
    assert quiet.status_code == 200
    assert quiet.json()["reply"]["audio_base64"] == []


def start_form(client: TestClient) -> str:
    session_id = client.post("/sessions", json={"language": "en", "speak": False}).json()[
        "session_id"
    ]
    reply = client.post(f"/sessions/{session_id}/form", json={"form_id": PMSBY_ID, "speak": False})
    assert reply.status_code == 200
    return session_id


def test_layout_describes_every_field_with_normalised_boxes(client: TestClient) -> None:
    session_id = start_form(client)
    layout = client.get(f"/sessions/{session_id}/layout").json()
    assert layout["form_title"]
    assert len(layout["pages"]) == 1
    assert layout["current"]
    statuses = {f["status"] for f in layout["fields"]}
    assert "current" in statuses
    assert "office" in statuses  # signature and bank boxes are shown but never filled
    current = [f for f in layout["fields"] if f["status"] == "current"]
    assert len(current) == 1
    assert current[0]["id"] == layout["current"]
    for field in layout["fields"]:
        assert field["boxes"], field["id"]
        for box in field["boxes"]:
            assert 0 <= box["x"] < 1
            assert 0 <= box["y"] < 1
            assert 0 < box["w"] <= 1
            assert 0 < box["h"] <= 1
            assert box["x"] + box["w"] <= 1.001
            assert box["y"] + box["h"] <= 1.001


def test_page_image_is_a_clean_png_of_the_requested_width(client: TestClient) -> None:
    session_id = start_form(client)
    response = client.get(f"/sessions/{session_id}/pages/0.png", params={"width": 900})
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content[:8] == b"\x89PNG\r\n\x1a\n"
    wide = client.get(f"/sessions/{session_id}/pages/0.png", params={"width": 1800}).content
    assert len(wide) > len(response.content)
    assert client.get(f"/sessions/{session_id}/pages/5.png").status_code == 404


def test_deleting_a_session_is_always_204_and_idempotent(client: TestClient) -> None:
    assert client.delete(f"/sessions/{'0' * 32}").status_code == 204
    assert client.delete(f"/sessions/{'0' * 32}").status_code == 204


def test_empty_text_is_rejected_by_validation(client: TestClient) -> None:
    assert client.post(f"/sessions/{'0' * 32}/say", json={"text": ""}).status_code == 422


def test_openapi_document_describes_the_reply(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    reply = spec["components"]["schemas"]["ReplyOut"]
    assert {"lines", "audio_base64", "phase", "items", "pdf_base64"} <= set(reply["properties"])
