"""Downloading a form: a real HTTP server on this machine, and the real address checks."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from boli.config.settings import REPO_ROOT
from boli.forms.fetch import FetchError, PdfFetcher

PDF = (REPO_ROOT / "fixtures/forms/pmsby_enrolment_en.pdf").read_bytes()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        routes: dict[str, tuple[int, str, bytes, dict[str, str]]] = {
            "/form.pdf": (200, "application/pdf", PDF, {}),
            "/page.html": (200, "text/html", b"<html>not a pdf</html>", {}),
            "/missing": (404, "text/plain", b"nope", {}),
            "/big.pdf": (200, "application/pdf", b"%PDF-" + b"0" * 5000, {}),
            "/hop": (302, "text/plain", b"", {"Location": "/form.pdf"}),
            "/loop": (302, "text/plain", b"", {"Location": "/loop"}),
        }
        status, kind, body, extra = routes.get(self.path, (404, "text/plain", b"", {}))
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        for key, value in extra.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # keep test output quiet
        return


@pytest.fixture(scope="module")
def base() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture
def local() -> PdfFetcher:
    return PdfFetcher(allow_local=True)


async def test_a_pdf_is_downloaded_intact(base: str, local: PdfFetcher) -> None:
    assert await local.fetch(f"{base}/form.pdf") == PDF


async def test_a_redirect_is_followed_to_the_pdf(base: str, local: PdfFetcher) -> None:
    assert await local.fetch(f"{base}/hop") == PDF


async def test_a_redirect_loop_gives_up(base: str, local: PdfFetcher) -> None:
    with pytest.raises(FetchError, match="redirects"):
        await local.fetch(f"{base}/loop")


async def test_a_web_page_is_not_a_form(base: str, local: PdfFetcher) -> None:
    with pytest.raises(FetchError, match="not a PDF"):
        await local.fetch(f"{base}/page.html")


async def test_an_error_page_is_refused(base: str, local: PdfFetcher) -> None:
    with pytest.raises(FetchError, match="404"):
        await local.fetch(f"{base}/missing")


async def test_a_file_over_the_limit_is_refused(base: str) -> None:
    small = PdfFetcher(allow_local=True, max_bytes=1000)
    with pytest.raises(FetchError, match="too large"):
        await small.fetch(f"{base}/big.pdf")


async def test_an_unreachable_server_is_a_fetch_error() -> None:
    with pytest.raises(FetchError):
        await PdfFetcher(allow_local=True).fetch("http://127.0.0.1:9/form.pdf")


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/form.pdf",  # not https
        "https://127.0.0.1/form.pdf",  # this machine
        "https://localhost/form.pdf",
        "https://10.0.0.5/form.pdf",  # private network
        "https://192.168.1.1/form.pdf",
        "https://169.254.169.254/latest/meta-data",  # cloud metadata
        "https://[::1]/form.pdf",
        "https://user:pass@example.com/form.pdf",  # embedded login
        "https://example.com:8080/form.pdf",  # unusual port
        "file:///etc/passwd",
        "ftp://example.com/form.pdf",
        "https:///form.pdf",
    ],
)
async def test_unsafe_addresses_are_refused_before_any_request(url: str) -> None:
    with pytest.raises(FetchError):
        await PdfFetcher().check_address(url)


async def test_a_public_address_passes_the_check() -> None:
    await PdfFetcher().check_address("https://93.184.216.34/form.pdf")  # a literal: no lookup


async def test_the_default_fetcher_will_not_talk_to_this_machine(base: str) -> None:
    with pytest.raises(FetchError):
        await PdfFetcher().fetch(f"{base}/form.pdf")
