"""Matching what a person asks for ("mujhe loan chahiye") to a form in the library."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from boli.adapters.llm.base import LLM, TextPart
from boli.config.languages import Language
from boli.forms.schema import FormSchema


class RouteDecision(BaseModel):
    action: Literal["choose", "ask", "search_online"] = Field(
        description="choose: one library form fits. ask: the request is too vague to tell, so "
        "ask ONE short question. search_online: the person clearly asked for a specific form, "
        "scheme or service and no library form fits; the app will then look for the official "
        "form on the internet."
    )
    form_id: str | None = Field(
        default=None, description="The id of the chosen library form; null unless action is choose"
    )
    spoken_reply: str = Field(
        description="What to say to the person, in their language: for choose, one short sentence "
        "saying what form it is and why (mention a prerequisite if there is one, e.g. a bank "
        "account is needed before a loan); for ask, ONE short question that would let you "
        "choose; for search_online, one short line saying you will look for it."
    )

    @property
    def needs_clarification(self) -> bool:
        return self.action == "ask"


SYSTEM_PROMPT = """You help people in India find the government form they need. You are given a \
library of forms and what the person said (already transcribed, in their language).

Choose the single best form from the library. Rules:
- Only choose a form whose purpose genuinely fits what the person asked for. A poor match is \
worse than none: it wastes their time and may mislead them.
- If the request could fit more than one form, or is too vague to name any form or service, use \
action ask: ONE short question that separates the options.
- Purpose decides first. Never choose a form of a different purpose because it happens to be \
in the person's language. Only when the SAME form exists in several languages, choose the \
copy printed in the person's own language (see language= on each form).
- If the person clearly names a specific form, scheme or service (for example "Atal Pension \
Yojana", "driving licence", "crop insurance") and nothing in the library fits it, use action \
search_online, not ask: do not question someone who has already told you what they need.
- Some needs have a prerequisite (for example a loan or a government benefit often needs a bank \
account first). If the best available form is the prerequisite, choose it and say why.
- Write spoken_reply in the person's own language and script, simple words, one or two short \
sentences, as if speaking to someone who cannot read well."""


def describe_library(forms: list[FormSchema]) -> str:
    lines = [f"- id={f.id} | language={f.language} | {f.title} | {f.purpose}" for f in forms]
    return "Library:\n" + "\n".join(lines)


async def route_form(
    llm: LLM,
    model: str,
    utterance: str,
    language: Language,
    library: list[FormSchema],
) -> RouteDecision:
    """Pick a form for `utterance`. The utterance is what the person said about their need, not
    personal data like numbers, so it is screened like any other LLM text."""
    result, _usage = await llm.structured(
        model=model,
        system=SYSTEM_PROMPT,
        content=[
            TextPart(
                f"{describe_library(library)}\n\n"
                f"The person speaks {language.english_name}. They said:\n{utterance}"
            )
        ],
        schema=RouteDecision,
        max_tokens=2000,
        thinking=False,  # a quick classification: reasoning only eats the budget
        screen_for_sensitive=False,  # the library text contains form helpline numbers
    )
    valid = {f.id for f in library}
    if result.form_id is not None and result.form_id not in valid:
        return RouteDecision(action="search_online", spoken_reply=result.spoken_reply)
    return result
