"""Tests of the HTTP helper against a real local HTTP server (not a mock of httpx)."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar

import httpx
import pytest

from sunke.adapters import http
from sunke.adapters.errors import ProviderError


class _Handler(BaseHTTPRequestHandler):
    # Sequence of (status, body) replies; the last one repeats.
    script: ClassVar[list[tuple[int, dict[str, object]]]] = []
    calls: ClassVar[int] = 0

    def do_POST(self) -> None:
        cls = type(self)
        index = min(cls.calls, len(cls.script) - 1)
        cls.calls += 1
        status, body = cls.script[index]
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture
def server() -> Iterator[tuple[str, type[_Handler]]]:
    handler = type("Handler", (_Handler,), {"script": [], "calls": 0})
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", handler
    httpd.shutdown()
    httpd.server_close()


async def test_transient_failure_is_retried_then_succeeds(
    server: tuple[str, type[_Handler]],
) -> None:
    url, handler = server
    handler.script = [(503, {"error": {"message": "busy"}}), (200, {"ok": True})]
    async with httpx.AsyncClient() as client:
        response = await http.post(client, "test", url, backoff_seconds=0.01, json={})
    assert response.json() == {"ok": True}
    assert handler.calls == 2


async def test_permanent_failure_is_not_retried_and_keeps_provider_message(
    server: tuple[str, type[_Handler]],
) -> None:
    url, handler = server
    handler.script = [(400, {"error": {"message": "bad speaker"}})]
    async with httpx.AsyncClient() as client:
        with pytest.raises(ProviderError, match="bad speaker") as info:
            await http.post(client, "test", url, backoff_seconds=0.01, json={})
    assert handler.calls == 1
    assert info.value.status == 400
    assert not info.value.transient


async def test_exhausted_retries_raise_a_transient_error(
    server: tuple[str, type[_Handler]],
) -> None:
    url, handler = server
    handler.script = [(500, {"detail": "boom"})]
    async with httpx.AsyncClient() as client:
        with pytest.raises(ProviderError) as info:
            await http.post(client, "test", url, retries=2, backoff_seconds=0.01, json={})
    assert handler.calls == 3
    assert info.value.transient


async def test_unreachable_server_is_a_transient_provider_error() -> None:
    async with httpx.AsyncClient() as client:
        with pytest.raises(ProviderError, match="network error") as info:
            await http.post(
                client, "test", "http://127.0.0.1:9", retries=0, backoff_seconds=0.01, json={}
            )
    assert info.value.transient


async def test_secrets_in_the_request_never_appear_in_the_error(
    server: tuple[str, type[_Handler]],
) -> None:
    url, handler = server
    handler.script = [(401, {"error": {"message": "invalid key"}})]
    async with httpx.AsyncClient() as client:
        with pytest.raises(ProviderError) as info:
            await http.post(
                client, "test", url, headers={"api-subscription-key": "TOPSECRET"}, json={}
            )
    assert "TOPSECRET" not in str(info.value)
