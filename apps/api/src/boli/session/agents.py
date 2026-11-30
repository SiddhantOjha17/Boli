"""The language agents, built with Pydantic AI.

Three agents, each with typed dependencies and a typed output:
  * interpreter: understands what the person said at this step of the conversation
  * briefer:     introduces a form field in the person's language (cached)
  * phraser:     writes the fixed spoken lines for a language (cached)
plus a small text agent that answers a person's question about a field.

None of them moves the conversation: the state machine in `flow.py` does. And none ever sees a
sensitive value: text is screened before every run, and sensitive answers are handled by code.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, replace
from enum import StrEnum

import httpx2
from anthropic import AsyncAnthropic

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, NativeOutput, RunContext
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings
from pydantic_ai.providers.anthropic import AnthropicProvider

from boli.adapters.errors import ProviderError
from boli.config.languages import Language
from boli.forms.schema import FormField, FormSchema
from boli.privacy import Redactor, SensitiveDataError, redactor
from boli.session.narration import (
    FieldBrief,
    NarrationCache,
    Phrases,
    brief_key,
    phrases_key,
)


def is_faithful(value: str, utterance: object) -> bool:
    """True if `value` is (nearly) a verbatim excerpt of what was said: at least 70% of its words
    occur in the utterance. Guards against the model summarising or inventing text."""
    from boli.text import normalize

    said = set(normalize(str(utterance)).split())
    words = normalize(value).split()
    if not words:
        return False
    return sum(w in said for w in words) / len(words) >= 0.7


log = logging.getLogger("boli.agents")


class Intent(StrEnum):
    ANSWER = "answer"  # gave the value asked for
    YES = "yes"
    NO = "no"
    SKIP = "skip"  # does not have it / wants to leave it blank
    REPEAT = "repeat"  # asks to hear the question again
    QUESTION = "question"  # asks what something means
    BACK = "back"  # wants to go back to the previous field
    CHANGE = "change"  # (read-back) wants to change a particular field
    DONE = "done"  # (read-back) everything is correct
    UNCLEAR = "unclear"  # nothing usable


class Interpretation(BaseModel):
    intent: Intent
    value: str | None = Field(
        default=None,
        description="For intent=answer on a free-text field: the answer itself, cleaned of "
        "filler like 'my name is', in the person's own language and script. Otherwise null.",
    )
    option_number: int | None = Field(
        default=None,
        description="For intent=answer on a choice field: the 1-based number of the option chosen",
    )
    field_number: int | None = Field(
        default=None,
        description="For intent=change: the 1-based number, from the list given, of the field "
        "the person wants to change",
    )
    question: str | None = Field(
        default=None, description="For intent=question: what they asked, briefly"
    )


Step = str  # "answering" | "confirming" | "readback"


@dataclass(frozen=True)
class InterpretDeps:
    language: str  # English name of the person's language
    step: Step
    field_label: str | None = None
    field_type: str | None = None
    options: tuple[str, ...] = ()
    pending: str | None = None  # a value awaiting yes/no (never a sensitive value)
    field_list: tuple[str, ...] = ()  # numbered labels, for read-back changes
    asked: str | None = None  # what the assistant just said, so a bare "no" has a meaning


INTERPRETER_INSTRUCTIONS = """You are the reader of an assistant that helps a person in India \
fill a government form by answering questions. The person writes in {language}: they type, or \
dictate with a speech-to-text app that types for them. You are given what they just wrote (it may \
contain typing or dictation mistakes) and the step of the conversation. \
Decide what they meant. You only classify and extract; you never reply to them.

Intents:
- answer: they gave the value that was asked for. For a free-text field put the value in \
`value`, copied WORD FOR WORD from what they wrote, in their own script. Remove only filler such \
as "my name is" / "मेरा नाम ... है" / "my address is". Never summarise, shorten, paraphrase, \
translate or correct it: an address or a description must keep every word they said, however \
long. For a choice \
field put the 1-based number of the matching option in `option_number`.
- yes / no: agreement or disagreement (only when a yes/no was asked, or a value awaits \
confirmation).
- skip: they do not have this information or want to leave it blank.
- repeat: they ask for the question again.
- question: they ask what something means or why it is needed; put it in `question`.
- back: they want to go back to the previous field.
- change: during the final read-back, they name a field to change; give its 1-based number.
- done: during the final read-back, they say everything is correct.
- unclear: nothing usable. Use this rather than guessing.

If a value is awaiting confirmation and they answer with a different value instead of yes/no, \
that is a new `answer`. Never invent a value that was not said."""


def _interpreter_context(ctx: RunContext[InterpretDeps]) -> str:
    d = ctx.deps
    lines = [f"Language of the person: {d.language}.", f"Step: {d.step}."]
    if d.field_label:
        lines.append(f"Field being asked: {d.field_label} (type: {d.field_type}).")
    if d.options:
        lines.append(
            "Options:\n" + "\n".join(f"{i}. {o}" for i, o in enumerate(d.options, start=1))
        )
    if d.asked:
        lines.append(f"The assistant just said to the person: {d.asked}")
    if d.pending is not None:
        lines.append(f"A value is awaiting confirmation: {d.pending}")
    if d.field_list:
        lines.append(
            "Fields on the form:\n"
            + "\n".join(f"{i}. {f}" for i, f in enumerate(d.field_list, start=1))
        )
    return "\n".join(lines)


BRIEFER_INSTRUCTIONS = """You introduce fields of an Indian government form to a person who may \
not read well, in their own language. Write the way a patient, respectful helper would speak \
aloud: simple everyday words, short sentences, polite form ("आप"-style where the language has it). \
Do not add information that is not needed. Keep numbers and codes as digits."""

PHRASER_INSTRUCTIONS = """You write the fixed lines of an assistant that helps people in India \
fill government forms, in the requested language and script. The person answers by typing (or by \
dictating into a text box), and each line is shown on screen and also read aloud to someone who \
may not read well: polite, warm, simple everyday words, short. Never say "I heard" or ask the \
person to "say" something; use "you wrote", "write" or "tell me". Keep placeholders such \
as {value}, {label} and {items} exactly as written, in curly braces, and place them naturally in \
the sentence."""

QUESTION_INSTRUCTIONS = """You answer a person's question about a government form field, in their \
language, in one or two short sentences of simple spoken words. If you are not sure, say so and \
suggest asking the bank or office staff. Never ask for or repeat personal numbers."""


class LanguageAgents:
    """Holds the Pydantic AI agents and the cache; the engine calls these methods."""

    def __init__(
        self,
        api_key: str,
        model_name: str,
        cache: NarrationCache,
        hider: Redactor = redactor,
        http_client: httpx2.AsyncClient | None = None,
    ) -> None:
        client = AsyncAnthropic(api_key=api_key, max_retries=4, http_client=http_client)
        provider = AnthropicProvider(anthropic_client=client)
        model = AnthropicModel(model_name, provider=provider)
        fast = AnthropicModelSettings(max_tokens=600, thinking=False)
        wide = AnthropicModelSettings(max_tokens=3000, thinking=False)
        self._cache = cache
        self._hider = hider

        self._interpreter = Agent(
            model,
            deps_type=InterpretDeps,
            output_type=NativeOutput(Interpretation),
            instructions=INTERPRETER_INSTRUCTIONS.replace("{language}", "the person's language"),
            model_settings=fast,
            retries=2,
        )
        self._interpreter.instructions(_interpreter_context)
        self._interpreter.output_validator(self._check_interpretation)

        self._briefer = Agent(
            model,
            output_type=NativeOutput(FieldBrief),
            instructions=BRIEFER_INSTRUCTIONS,
            model_settings=wide,
            retries=2,
        )
        self._phraser = Agent(
            model,
            output_type=NativeOutput(Phrases),
            instructions=PHRASER_INSTRUCTIONS,
            model_settings=wide,
            retries=2,
        )
        self._asker = Agent(
            model, output_type=str, instructions=QUESTION_INSTRUCTIONS, model_settings=fast
        )

    @staticmethod
    def _check_interpretation(
        ctx: RunContext[InterpretDeps], result: Interpretation
    ) -> Interpretation:
        deps = ctx.deps
        if result.intent is Intent.ANSWER:
            if deps.options:
                n = result.option_number
                if n is None or not 1 <= n <= len(deps.options):
                    raise ModelRetry(f"option_number must be between 1 and {len(deps.options)}")
            elif not (result.value and result.value.strip()):
                raise ModelRetry("an answer needs a non-empty value")
            elif not is_faithful(result.value, ctx.prompt):
                raise ModelRetry("value must be copied word for word from what the person said")
        if result.intent is Intent.CHANGE:
            n = result.field_number
            if n is None or not 1 <= n <= len(deps.field_list):
                raise ModelRetry(f"field_number must be between 1 and {len(deps.field_list)}")
        return result

    async def interpret(self, utterance: str, deps: InterpretDeps) -> Interpretation:
        """Understand `utterance`. Raises SensitiveDataError if it holds a number-like secret:
        callers must route sensitive answers through code instead."""
        self._hider.ensure_clean(utterance, destination="the interpreter agent")
        if deps.asked:
            try:  # the last line may have held a number; if so, do not send it
                self._hider.ensure_clean(deps.asked, destination="the interpreter agent")
            except SensitiveDataError:
                deps = replace(deps, asked=None)
        try:
            result = await self._interpreter.run(utterance, deps=deps)
        except Exception as exc:  # pydantic-ai raises several types; callers treat all alike
            # Log the real cause (class and a short, redacted message) so a failure can be traced.
            reason = self._hider.redact(str(exc))[:240]
            log.warning("interpreter failed: %s: %s", type(exc).__name__, reason)
            raise ProviderError("anthropic", f"interpreter failed: {type(exc).__name__}") from exc
        return result.output

    async def brief(self, form: FormSchema, field: FormField, language: Language) -> FieldBrief:
        key = brief_key(form.id, field.id, language.id)
        cached = self._cache.get(key)
        if cached is not None:
            return FieldBrief.model_validate_json(cached)
        options = [o.label for o in field.options]
        position = next((i for i, f in enumerate(form.fields) if f.id == field.id), 0)
        before = form.fields[position - 1].label if position > 0 else None
        prompt = (
            f"Language: {language.english_name} ({language.name}).\n"
            f"Form: {form.title} - {form.purpose}\n"
            f"Field label as printed on the form (form language '{form.language}'): {field.label}\n"
            f"Field type: {field.type.value}. Section: {field.section or '-'}.\n"
            f"The field printed just before this one (for context; a label such as 'if yes, "
            f"details' refers to it): {before or 'none (this is the first field)'}\n"
            f"Options on the form: {options or 'none'}.\n"
            "Write the brief for this field."
        )
        result = await self._briefer.run(prompt)
        brief = result.output
        if options and len(brief.option_labels) != len(options):
            brief = brief.model_copy(update={"option_labels": options})
        self._cache.put(key, brief.model_dump_json())
        return brief

    async def phrases(self, language: Language) -> Phrases:
        key = phrases_key(language.id)
        cached = self._cache.get(key)
        if cached is not None:
            return Phrases.model_validate_json(cached)
        prompt = (
            f"Language: {language.english_name} ({language.name}). Write every line below in this "
            "language and script. Each field of the output describes the line it must contain."
        )
        result = await self._phraser.run(prompt)
        self._cache.put(key, result.output.model_dump_json())
        return result.output

    async def answer_question(
        self, question: str, form: FormSchema, field: FormField | None, language: Language
    ) -> str | None:
        """An answer to the person's question, or None if the model could not be reached (the
        conversation then simply asks its question again)."""
        self._hider.ensure_clean(question, destination="the question agent")
        context = f"Form: {form.title} - {form.purpose}.\n"
        if field is not None:
            context += f"The person is being asked for: {field.label} (type {field.type.value}).\n"
        try:
            result = await self._asker.run(
                f"{context}Language to answer in: {language.english_name}.\nQuestion: {question}"
            )
        except Exception as exc:
            reason = self._hider.redact(str(exc))[:240]
            log.warning("question agent failed: %s: %s", type(exc).__name__, reason)
            return None
        return result.output
