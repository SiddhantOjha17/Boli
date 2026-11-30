"""The app must start, and show its screens, with no API keys and no .env file."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from boli.api.app import create_app
from boli.config.settings import Settings


def no_env_file(**given: str | None) -> Settings:
    """Settings as on a machine with no .env file and no keys in its environment: only what is
    passed in counts (explicit values win over environment variables)."""
    keys: dict[str, str | None] = {"sarvam_api_key": None, "anthropic_api_key": None}
    return Settings(_env_file=None, **(keys | given))  # pyright: ignore[reportCallIssue]


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(settings=no_env_file()))


def test_it_starts_and_says_which_keys_are_missing(client: TestClient) -> None:
    with client:
        body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["keys_set"] is False
    assert body["missing_keys"] == ["SARVAM_API_KEY", "ANTHROPIC_API_KEY"]


def test_the_language_list_needs_no_key(client: TestClient) -> None:
    with client:
        languages = client.get("/languages").json()
    assert len(languages) == 11
    assert {"hi", "en", "ta"} <= {lang["id"] for lang in languages}


def test_the_library_list_is_empty_not_an_error(client: TestClient) -> None:
    with client:
        reply = client.get("/library")
    assert reply.status_code == 200
    assert reply.json() == []


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("post", "/sessions", {"language": "en", "speak": False}),
        ("post", "/sessions/abc/say", {"text": "hello", "speak": False}),
        ("get", "/sessions/abc/layout", None),
    ],
)
def test_anything_that_needs_a_key_says_the_key_is_not_set(
    client: TestClient, method: str, path: str, body: dict[str, object] | None
) -> None:
    with client:
        reply = getattr(client, method)(path, **({"json": body} if body else {}))
    assert reply.status_code == 503
    detail = reply.json()["detail"]
    assert "not set" in detail
    assert "SARVAM_API_KEY" in detail
    assert ".env.example" in detail


def test_one_missing_key_is_named_alone() -> None:
    settings = no_env_file(anthropic_api_key="x")
    with TestClient(create_app(settings=settings)) as client:
        assert client.get("/health").json()["missing_keys"] == ["SARVAM_API_KEY"]
