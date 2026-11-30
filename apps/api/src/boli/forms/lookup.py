"""Finding a form that is not in the library: search the web, choose the official PDF, download it.

Three small steps, each testable on its own: a search (Claude with its web search tool) that
returns real result addresses; a choice among ONLY those addresses (so the model cannot invent
one); and a guarded download (`PdfFetcher`).
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit

from pydantic import BaseModel, Field

from boli.adapters.llm.base import LLM, TextPart
from boli.config.languages import Language
from boli.forms.fetch import FetchError, PdfFetcher
from boli.forms.pdfio import PdfError, open_pdf, page_infos
from boli.privacy import Redactor, redactor

log = logging.getLogger("boli.lookup")

MAX_TRIES = 3  # download at most this many of the chosen results
MAX_PAGES = 8  # reading a form costs a model call per page
MIN_FIELDS = 3  # fewer fields than this and the document is a notice or a list, not a form


class SearchHit(BaseModel):
    url: str
    title: str


class WebSearch(Protocol):
    async def search(self, need: str, language: Language) -> list[SearchHit]:
        """Real search results for the official blank form that fits `need`."""
        ...


class FormChoice(BaseModel):
    urls: list[str] = Field(
        description="Addresses of the best candidates, best first, copied exactly from the list. "
        "Only direct links to a blank form PDF; empty if none looks right.",
        max_length=MAX_TRIES,
    )
    spoken_reply: str = Field(
        description="One short sentence in the person's language and script, telling them which "
        "form you found and where it is from, and that you will now ask them its questions. Write "
        "the literal text {source} where the website name goes (the app fills in the real one). "
        "Empty if urls is empty."
    )


CHOICE_PROMPT = """You help people in India get the official blank form they need. You are given \
what the person asked for and real web search results (address and title). Choose up to three \
results that are a DIRECT link to the blank form as a PDF.

Rules:
- Prefer the official source: government (.gov.in, .nic.in), the department, the bank or the \
body that issues the form. A direct PDF on another host is acceptable only if it is clearly the \
unaltered genuine form (the title carries the form's own name or number and the issuing body). \
Never choose an agent, aggregator or "apply now" site.
- The form must genuinely be what the person asked for. A circular, notification, guideline or \
a different form is wrong. If nothing fits, return no addresses.
- Copy addresses exactly from the list; never write one that is not there.
- Several copies of the same form (different states) are fine: prefer the national or central \
one, and one in English or the person's language."""


@dataclass(frozen=True)
class FoundForm:
    pdf: bytes
    url: str
    spoken_reply: str


def _list_hits(hits: list[SearchHit]) -> str:
    return "Search results:\n" + "\n".join(f"- {h.url} | {h.title}" for h in hits)


def usable_pdf(pdf: bytes) -> bool:
    """A readable PDF of a size the pipeline will take."""
    try:
        pages = len(page_infos(open_pdf(pdf)))
        return 0 < pages <= MAX_PAGES
    except PdfError:
        return False


class FormFinder:
    def __init__(
        self,
        search: WebSearch,
        llm: LLM,
        model: str,
        fetcher: PdfFetcher,
        hider: Redactor = redactor,
    ) -> None:
        self._search = search
        self._llm = llm
        self._model = model
        self._fetcher = fetcher
        self._hider = hider

    async def candidates(self, need: str, language: Language) -> AsyncIterator[FoundForm]:
        """Downloaded, usable PDFs for `need`, best first; the caller reads each and keeps the
        first that really is a form. Provider and privacy errors propagate; a bad download just
        moves on to the next one."""
        # What leaves for the web is only the need ("a form for crop insurance").
        self._hider.ensure_clean(need, destination="web search")
        hits = await self._search.search(need, language)
        if not hits:
            return
        known = {h.url for h in hits}
        choice, _usage = await self._llm.structured(
            model=self._model,
            system=CHOICE_PROMPT,
            content=[
                TextPart(
                    f"The person speaks {language.english_name}. They asked for: {need}\n\n"
                    f"{_list_hits(hits)}"
                )
            ],
            schema=FormChoice,
            max_tokens=1000,
            thinking=False,
            screen_for_sensitive=False,  # public search results can hold helpline numbers
        )
        for url in [u for u in choice.urls if u in known][:MAX_TRIES]:
            try:
                pdf = await self._fetcher.fetch(url)
            except FetchError as exc:
                log.info("candidate rejected (%s): %s", urlsplit(url).hostname, exc)
                continue
            if not usable_pdf(pdf):
                log.info("candidate rejected (%s): not a usable PDF", urlsplit(url).hostname)
                continue
            host = urlsplit(url).hostname or ""
            yield FoundForm(
                pdf=pdf, url=url, spoken_reply=choice.spoken_reply.replace("{source}", host)
            )
