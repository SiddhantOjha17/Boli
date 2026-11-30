"""Downloading a blank form from the internet, safely.

The address comes from a web search, so it is untrusted: it could point at this machine, at the
local network, or at something huge. Every address (and every redirect) is checked before any
request is made, and only a real PDF of a sensible size is accepted.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

import httpx

MAX_BYTES = 15 * 1024 * 1024
MAX_REDIRECTS = 3
TIMEOUT = httpx.Timeout(25.0, connect=8.0)
USER_AGENT = "Boli/1.0 (form lookup)"


class FetchError(RuntimeError):
    """The address is not allowed, cannot be reached, or is not a usable PDF."""


class PdfFetcher:
    """`allow_local` exists only so tests can talk to a server on this machine; the app never
    sets it."""

    def __init__(
        self,
        *,
        allow_local: bool = False,
        max_bytes: int = MAX_BYTES,
        timeout: httpx.Timeout = TIMEOUT,
    ) -> None:
        self._allow_local = allow_local
        self._max_bytes = max_bytes
        self._timeout = timeout

    async def fetch(self, url: str) -> bytes:
        async with httpx.AsyncClient(
            timeout=self._timeout, follow_redirects=False, headers={"User-Agent": USER_AGENT}
        ) as client:
            current = url
            for _ in range(MAX_REDIRECTS + 1):
                await self.check_address(current)
                try:
                    async with client.stream("GET", current) as response:
                        if response.is_redirect:
                            location = response.headers.get("location")
                            if not location:
                                raise FetchError("redirect without a destination")
                            current = str(httpx.URL(current).join(location))
                            continue
                        if response.status_code != 200:
                            raise FetchError(f"the site answered {response.status_code}")
                        return await self._read(response)
                except httpx.HTTPError as exc:
                    raise FetchError(f"could not download: {type(exc).__name__}") from exc
        raise FetchError("too many redirects")

    async def _read(self, response: httpx.Response) -> bytes:
        declared = response.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > self._max_bytes:
            raise FetchError("file is too large")
        data = bytearray()
        async for chunk in response.aiter_bytes():
            data.extend(chunk)
            if len(data) > self._max_bytes:
                raise FetchError("file is too large")
        if bytes(data[:5]) != b"%PDF-":
            raise FetchError("not a PDF")
        return bytes(data)

    async def check_address(self, url: str) -> None:
        """Raise FetchError unless `url` is a public https address."""
        parts = urlsplit(url)
        host = parts.hostname
        if parts.scheme not in ("https", "http") or not host:
            raise FetchError("not a web address")
        if parts.username or parts.password:
            raise FetchError("addresses with a login are not allowed")
        if self._allow_local:
            return
        if parts.scheme != "https":
            raise FetchError("only https addresses are allowed")
        try:
            port = parts.port
        except ValueError as exc:
            raise FetchError("bad port") from exc
        if port not in (None, 443):
            raise FetchError("unusual ports are not allowed")
        for address in await _resolve(host, port or 443):
            if not address.is_global:
                raise FetchError("the address points to a private network")


async def _resolve(host: str, port: int) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        return [literal]
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise FetchError("the site could not be found") from exc
    addresses = [ipaddress.ip_address(str(info[4][0])) for info in infos]
    if not addresses:
        raise FetchError("the site could not be found")
    return addresses
