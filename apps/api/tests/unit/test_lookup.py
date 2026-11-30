# pyright: reportUnknownMemberType=false
"""Pieces of the online form lookup that need no network."""

from __future__ import annotations

import pymupdf
import pytest

from boli.adapters.llm.claude import ClaudeLLM
from boli.adapters.search.claude import ClaudeWebSearch
from boli.config.languages import get_registry
from boli.config.settings import REPO_ROOT
from boli.forms.fetch import PdfFetcher
from boli.forms.lookup import MAX_PAGES, FormFinder, usable_pdf
from boli.privacy import SensitiveDataError

FORMS = REPO_ROOT / "fixtures" / "forms"


def blank_pdf(pages: int) -> bytes:
    doc = pymupdf.open()
    for _ in range(pages):
        doc.new_page()
    return doc.tobytes()


def test_a_normal_form_is_usable() -> None:
    assert usable_pdf((FORMS / "pmsby_enrolment_en.pdf").read_bytes())


def test_too_many_pages_are_not_usable() -> None:
    assert usable_pdf(blank_pdf(MAX_PAGES))
    assert not usable_pdf(blank_pdf(MAX_PAGES + 1))


def test_bytes_that_are_not_a_pdf_are_not_usable() -> None:
    assert not usable_pdf(b"%PDF-1.4 but then nonsense")
    assert not usable_pdf(b"")


async def test_numbers_in_the_need_never_leave_for_the_web() -> None:
    # real clients with a rejected key: the privacy check must stop the request before any call
    finder = FormFinder(
        ClaudeWebSearch("sk-ant-not-a-real-key", "claude-haiku-5-5", max_retries=0),
        ClaudeLLM("sk-ant-not-a-real-key", max_retries=0),
        "claude-haiku-5-5",
        PdfFetcher(),
    )
    with pytest.raises(SensitiveDataError):
        async for _ in finder.candidates(
            "a form for Aadhaar 2345 6789 0124", get_registry().get("en")
        ):
            pass
