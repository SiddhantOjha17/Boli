"""Web search through Claude's own search tool: it runs on Anthropic's servers and returns the
real result addresses, which are all this module keeps."""

from __future__ import annotations

import anthropic

from boli.adapters.errors import ProviderError
from boli.config.languages import Language
from boli.forms.lookup import SearchHit

MAX_SEARCHES = 3

# Sites that sell or repackage forms rather than publish them; they crowd out the real source.
BLOCKED_DOMAINS = [
    "scribd.com",
    "pdffiller.com",
    "cleartax.in",
    "paisabazaar.com",
    "bankbazaar.com",
    "goodreturns.in",
    "indialends.com",
    "autoaof.com",
    "caclubindia.com",
    "visament.com",
    "1pdf.in",
    "pinterest.com",
    "youtube.com",
]

SYSTEM = (
    "You find official blank application forms for people in India. Search the web for the "
    "form the person asked for. Look for a direct link to the blank form as a PDF: search the "
    "form's own name with 'filetype:pdf' and, for government forms, 'site:gov.in' or "
    "'site:nic.in'; try the issuing department or bank's own site. Reply with one short line; "
    "the search results are what matter."
)


class ClaudeWebSearch:
    name = "anthropic"

    def __init__(self, api_key: str, model: str, *, max_retries: int = 2) -> None:
        self._client = anthropic.AsyncAnthropic(api_key=api_key, max_retries=max_retries)
        self._model = model

    async def search(self, need: str, language: Language) -> list[SearchHit]:
        try:
            message = await self._client.messages.create(
                model=self._model,
                max_tokens=1500,
                system=SYSTEM,
                tools=[
                    {
                        "type": "web_search_20250305",
                        "name": "web_search",
                        "max_uses": MAX_SEARCHES,
                        "blocked_domains": BLOCKED_DOMAINS,
                    }
                ],
                messages=[
                    {
                        "role": "user",
                        "content": (
                            f"The person speaks {language.english_name}. They need this form "
                            f"(in India): {need}\nFind the official blank form as a PDF."
                        ),
                    }
                ],
            )
        except anthropic.APIStatusError as exc:
            transient = exc.status_code in (429, 500, 502, 503, 529)
            raise ProviderError(
                self.name, exc.message[:300], status=exc.status_code, transient=transient
            ) from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderError(self.name, "network error", transient=True) from exc

        hits: list[SearchHit] = []
        seen: set[str] = set()
        for block in message.content:
            if block.type != "web_search_tool_result" or not isinstance(block.content, list):
                continue
            for result in block.content:
                if result.url not in seen:
                    seen.add(result.url)
                    hits.append(SearchHit(url=result.url, title=result.title))
        return hits
