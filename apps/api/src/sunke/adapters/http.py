"""HTTP helper: one place for timeouts, retries and error translation."""

from __future__ import annotations

import asyncio
from typing import Any, cast

import httpx
from pydantic import BaseModel, ValidationError

from sunke.adapters.errors import ProviderError

DEFAULT_TIMEOUT = httpx.Timeout(30.0, connect=10.0)
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=DEFAULT_TIMEOUT)


def _message(response: httpx.Response) -> str:
    try:
        body: object = response.json()
    except ValueError:
        return response.text[:300]
    if isinstance(body, dict):
        payload = cast("dict[str, object]", body)
        error = payload.get("error", payload.get("detail", payload))
        if isinstance(error, dict):
            detail = cast("dict[str, object]", error)
            return str(detail.get("message", detail))[:300]
        return str(error)[:300]
    return str(body)[:300]


def parse[T: BaseModel](provider: str, response: httpx.Response, model: type[T]) -> T:
    """Validate a provider response body; a malformed body is a provider failure."""
    try:
        return model.model_validate_json(response.content)
    except ValidationError as exc:
        message = f"unexpected response shape ({exc.error_count()} errors)"
        raise ProviderError(provider, message) from exc


async def post(
    client: httpx.AsyncClient,
    provider: str,
    url: str,
    *,
    retries: int = 2,
    backoff_seconds: float = 0.5,
    **kwargs: Any,
) -> httpx.Response:
    """POST with retries on transient failures; raises ProviderError otherwise.

    Request bodies and headers are never included in error messages, because they can contain
    API keys and personal data.
    """
    last: ProviderError | None = None
    for attempt in range(retries + 1):
        try:
            response = await client.post(url, **kwargs)
        except httpx.TransportError as exc:
            last = ProviderError(provider, f"network error: {type(exc).__name__}", transient=True)
        else:
            if response.is_success:
                return response
            transient = response.status_code in RETRY_STATUSES
            last = ProviderError(
                provider, _message(response), status=response.status_code, transient=transient
            )
            if not transient:
                raise last
        if attempt < retries:
            await asyncio.sleep(backoff_seconds * (2**attempt))
    assert last is not None
    raise last
