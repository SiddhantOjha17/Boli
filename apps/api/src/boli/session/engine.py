"""The conversation engine: one typed or dictated turn in, one spoken reply out.

Per turn: typed text (dictated with the Wispr app, or typed) -> understand (code for numbers,
dates and codes; a Pydantic AI agent for everything else) -> state machine step -> lines in
the person's language -> speech (TTS).
The state machine in `flow.py` decides what happens; this module wires the parts together.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from boli.adapters.errors import ProviderError
from boli.adapters.llm.base import LLM
from boli.adapters.text.base import Translator, Transliterator
from boli.adapters.tts.base import TextToSpeech
from boli.config.languages import Language, LanguageRegistry
from boli.forms.field_types import FieldType
from boli.forms.ingest import to_pdf
from boli.forms.lookup import MIN_FIELDS, FormFinder
from boli.forms.pdfio import PdfError, content_hash
from boli.forms.reader import FormReader, VisionUnavailableError
from boli.forms.routing import RouteDecision, route_form
from boli.forms.schema import FormField, FormSchema
from boli.forms.store import FormStore
from boli.pdf.prepare import PreparedFill, prepare_fill
from boli.pdf.preview import render_page_png, render_pages_jpeg
from boli.pdf.writer import FieldFill, fill_form
from boli.privacy import SensitiveDataError
from boli.session import flow
from boli.session.agents import Intent, Interpretation, InterpretDeps, LanguageAgents
from boli.session.capture import Captured, capture, is_code_field, speakable
from boli.session.layout import Layout, build_layout
from boli.session.narration import FieldBrief, Phrases
from boli.session.quick import quick_intent
from boli.session.state import Answer, Phase, Session
from boli.session.store import SessionStore
from boli.validators.registry import validate
from boli.validators.result import Reason

log = logging.getLogger("boli.engine")
TTS_CHUNK_CHARS = 450

# Whether the current call should produce spoken audio. Set at the public entry points so the
# many internal helpers need no extra parameter; each call (task) has its own value.
_SPEAKING: ContextVar[bool] = ContextVar("boli_speaking", default=True)


@asynccontextmanager
async def speaking(speak: bool) -> AsyncGenerator[None]:
    token = _SPEAKING.set(speak)
    try:
        yield
    finally:
        _SPEAKING.reset(token)


BRIEF_CONCURRENCY = 8


class UnknownFormError(LookupError):
    """The requested form id is not in the library."""


class TextServices(Translator, Transliterator, Protocol):
    """Translation and transliteration (one object, e.g. SarvamText)."""


class PdfSource(Protocol):
    async def get(self, form_id: str) -> bytes | None: ...


class DirectoryPdfSource:
    """Blank library forms on disk, found by the hash of their bytes."""

    def __init__(self, *directories: Path) -> None:
        self._dirs = directories
        self._index: dict[str, Path] | None = None

    def _build(self) -> dict[str, Path]:
        index: dict[str, Path] = {}
        for directory in self._dirs:
            for path in directory.rglob("*.pdf"):
                index[content_hash(path.read_bytes())] = path
        return index

    async def get(self, form_id: str) -> bytes | None:
        if self._index is None:
            self._index = await asyncio.to_thread(self._build)
        path = self._index.get(form_id)
        return await asyncio.to_thread(path.read_bytes) if path else None


@dataclass(frozen=True)
class Services:
    store: SessionStore
    agents: LanguageAgents
    llm: LLM
    reader: FormReader
    forms: FormStore
    pdfs: PdfSource
    text: TextServices
    registry: LanguageRegistry
    routing_model: str
    tts: TextToSpeech | None = None
    finder: FormFinder | None = None  # looks a form up online when the library has none
    today: Callable[[], date] = date.today


class ReadbackItem(BaseModel):
    field_id: str
    label: str  # the field's name in the person's language
    value: str | None  # what they said, None if left blank


class Reply(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    lines: list[str]  # what to say, in the person's language
    audio: list[bytes] = Field(default_factory=lambda: [], exclude=True)
    phase: Phase
    field_id: str | None = None  # the field being asked, to highlight on screen
    field_label: str | None = None  # its name in the person's language
    form_title: str | None = None
    items: list[ReadbackItem] = Field(default_factory=lambda: [])  # filled during read-back
    progress: tuple[int, int] = (0, 0)
    pdf: bytes | None = Field(default=None, exclude=True)
    result_pages: list[bytes] = Field(default_factory=lambda: [], exclude=True)  # JPEGs
    attention: list[str] = Field(default_factory=lambda: [])  # fields to double-check on paper

    @property
    def text(self) -> str:
        return " ".join(self.lines)


_INVALID_LINES: dict[Reason, str] = {
    Reason.WRONG_LENGTH: "invalid_wrong_length",
    Reason.NOT_DIGITS: "invalid_not_digits",
    Reason.BAD_CHECKSUM: "invalid_bad_checksum",
    Reason.NOT_A_DATE: "invalid_date",
    Reason.IMPOSSIBLE_DATE: "invalid_date",
    Reason.FUTURE_DATE: "invalid_date",
    Reason.TOO_OLD: "invalid_date",
}


def _chunk(lines: list[str], limit: int = TTS_CHUNK_CHARS) -> list[str]:
    chunks: list[str] = []
    current = ""
    for line in lines:
        if current and len(current) + 1 + len(line) > limit:
            chunks.append(current)
            current = line
        else:
            current = f"{current} {line}".strip()
    if current:
        chunks.append(current)
    return chunks


class ConversationEngine:
    def __init__(self, services: Services) -> None:
        self._s = services
        self._locks: dict[str, asyncio.Lock] = {}

    # ---------------------------------------------------------------- public API --------

    async def start(self, language_id: str, *, speak: bool = True) -> tuple[Session, Reply]:
        language = self._s.registry.get(language_id)
        session = self._s.store.create(language_id)
        phrases = await self._s.agents.phrases(language)
        async with speaking(speak):
            return session, await self._reply(session, [phrases.greeting])

    async def route_need(self, session_id: str, utterance: str, *, speak: bool = True) -> Reply:
        """The person said what they need ('I need a loan'): find the form, or ask one question."""
        async with self._lock(session_id), speaking(speak):
            return await self._find_form(self._s.store.get(session_id), utterance)

    async def _find_form(self, session: Session, need: str) -> Reply:
        """Match the need to a library form; failing that, look for the official form online."""
        language = self._language(session)
        library = await self._s.forms.library()
        decision = await self._route(need, language, library)
        if decision is None:
            phrases = await self._s.agents.phrases(language)
            return await self._reply(session, [phrases.not_understood])
        if decision.form_id is None:
            if decision.action != "search_online" or self._s.finder is None:
                return await self._reply(session, [decision.spoken_reply])
            return await self._look_online(session, need, language)
        form = next(f for f in library if f.id == decision.form_id)
        return await self._begin_form(session, form, None, [decision.spoken_reply])

    async def _look_online(self, session: Session, need: str, language: Language) -> Reply:
        """Nothing in the library fits: find the official form on the web, read it, and start."""
        assert self._s.finder is not None
        phrases = await self._s.agents.phrases(language)
        try:
            async for found in self._s.finder.candidates(need, language):
                try:
                    form = await self._s.reader.read(found.pdf)
                except (PdfError, VisionUnavailableError) as exc:
                    log.info("online candidate unreadable: %s", type(exc).__name__)
                    continue
                if len(form.fillable_fields()) < MIN_FIELDS:
                    log.info("online candidate has no form fields: %s", form.title)
                    continue
                log.info("form found online and read: %s", urlsplit(found.url).hostname)
                return await self._begin_form(session, form, found.pdf, [found.spoken_reply])
        except (ProviderError, SensitiveDataError) as exc:
            log.warning("online form lookup failed: %s", type(exc).__name__)
        return await self._reply(session, [phrases.form_lookup_failed])

    async def choose_form(self, session_id: str, form_id: str, *, speak: bool = True) -> Reply:
        async with self._lock(session_id), speaking(speak):
            session = self._s.store.get(session_id)
            form = await self._s.forms.get(form_id)
            if form is None:
                raise UnknownFormError(form_id)
            return await self._begin_form(session, form, None, [])

    async def upload_form(self, session_id: str, data: bytes, *, speak: bool = True) -> Reply:
        """The person photographed or uploaded the form they were handed."""
        async with self._lock(session_id), speaking(speak):
            session = self._s.store.get(session_id)
            pdf = to_pdf(data)
            form = await self._s.reader.read(pdf)
            return await self._begin_form(session, form, pdf, [])

    async def say(self, session_id: str, utterance: str, *, speak: bool = True) -> Reply:
        """One turn from text: dictated with the Wispr app, or typed."""
        async with self._lock(session_id), speaking(speak):
            session = self._s.store.get(session_id)
            return await self._turn(session, utterance.strip())

    def wipe(self, session_id: str) -> None:
        self._s.store.wipe(session_id)
        self._locks.pop(session_id, None)

    # ------------------------------------------------------------------- internals ------

    def _lock(self, session_id: str) -> asyncio.Lock:
        return self._locks.setdefault(session_id, asyncio.Lock())

    def _language(self, session: Session) -> Language:
        return self._s.registry.get(session.user_language)

    def _form_language(self, session: Session) -> Language:
        assert session.form is not None
        return self._s.registry.get(session.form.language)

    async def _route(
        self, utterance: str, language: Language, library: list[FormSchema]
    ) -> RouteDecision | None:
        """Find the form for what was said; None if the model could not be reached, in which case
        the person is simply asked to say it again."""
        try:
            return await route_form(
                self._s.llm, self._s.routing_model, utterance, language, library
            )
        except ProviderError as exc:
            log.warning("routing failed: status=%s", exc.status)
            return None

    async def _brief(self, session: Session, field: FormField) -> FieldBrief:
        assert session.form is not None
        return await self._s.agents.brief(session.form, field, self._language(session))

    async def _warm_briefs(self, session: Session) -> None:
        assert session.form is not None
        gate = asyncio.Semaphore(BRIEF_CONCURRENCY)

        async def one(field: FormField) -> None:
            async with gate:
                await self._brief(session, field)

        await asyncio.gather(*(one(f) for f in session.form.fillable_fields()))

    async def _voice(self, session: Session, lines: list[str]) -> list[bytes]:
        if self._s.tts is None or not lines or not _SPEAKING.get():
            return []
        language = self._language(session)
        tts = self._s.tts
        speeches = await asyncio.gather(
            *(tts.synthesize(chunk, language, sample_rate=22_050) for chunk in _chunk(lines))
        )
        return [s.wav for s in speeches]

    async def _reply(
        self,
        session: Session,
        lines: list[str],
        *,
        pdf: bytes | None = None,
        result_pages: list[bytes] | None = None,
        attention: list[str] | None = None,
        last_prompt: str | None = None,
    ) -> Reply:
        if last_prompt is not None:
            session = session.model_copy(update={"last_prompt": last_prompt})
        self._s.store.put(session)
        field = flow.current_field(session) if session.form is not None else None
        field_label = (await self._brief(session, field)).label if field else None
        items: list[ReadbackItem] = []
        if session.phase is Phase.READBACK and session.form is not None:
            for f, answer in flow.readback_items(session):
                label = (await self._brief(session, f)).label
                items.append(
                    ReadbackItem(field_id=f.id, label=label, value=answer.heard if answer else None)
                )
        return Reply(
            lines=lines,
            audio=await self._voice(session, lines),
            phase=session.phase,
            field_id=field.id if field else None,
            field_label=field_label,
            form_title=session.form.title if session.form else None,
            items=items,
            progress=flow.progress(session) if session.form is not None else (0, 0),
            pdf=pdf,
            result_pages=result_pages or [],
            attention=attention or [],
        )

    async def _begin_form(
        self, session: Session, form: FormSchema, pdf: bytes | None, prefix: list[str]
    ) -> Reply:
        blank = pdf or await self._s.pdfs.get(form.id)
        if blank is None:
            raise LookupError(f"no PDF available for form {form.id}")
        started = flow.start_collecting(session, form).model_copy(update={"pdf": blank})
        await self._warm_briefs(started)
        form = await self._without_office_fields(started, form)
        started = flow.start_collecting(started, form).model_copy(update={"pdf": blank})
        phrases = await self._s.agents.phrases(self._language(started))
        lines = list(prefix)
        skipped = [f for f in form.fields if not f.fillable]
        if skipped:
            reasons = {
                "photo": phrases.reason_photo,
                "signature": phrases.reason_signature,
                "office_use": phrases.reason_office_use,
            }
            items = sorted({reasons[f.skip_reason] for f in skipped if f.skip_reason})
            lines.append(phrases.skipped_notice.format(items=", ".join(items)))
        return await self._continue(started, lines, phrases)

    async def _without_office_fields(self, session: Session, form: FormSchema) -> FormSchema:
        """Mark fields the applicant should not fill (serial numbers, office use) as skipped, so
        they are announced with the other office boxes and never asked."""
        fields: list[FormField] = []
        for field in form.fields:
            if field.fillable and not (await self._brief(session, field)).applicant_fills:
                field = field.model_copy(update={"skip_reason": "office_use"})
            fields.append(field)
        return form.model_copy(update={"fields": tuple(fields)})

    async def change_field(self, session_id: str, field_id: str, *, speak: bool = True) -> Reply:
        """From the review: ask one field again. Only valid while reviewing."""
        async with self._lock(session_id), speaking(speak):
            session = self._s.store.get(session_id)
            if session.phase is not Phase.READBACK:
                raise flow.FlowError("answers can only be changed while reviewing them")
            phrases = await self._s.agents.phrases(self._language(session))
            moved = flow.begin_correction(session, field_id)
            return await self._continue(moved, [], phrases)

    async def layout(self, session_id: str) -> Layout:
        """Where each field sits on the page and how far the person has got."""
        session = self._s.store.get(session_id)
        if session.form is None:
            raise flow.FlowError("no form chosen yet")
        briefs: dict[str, FieldBrief] = {}
        for field in session.form.fields:
            if field.fillable:
                briefs[field.id] = await self._brief(session, field)
        return build_layout(session, briefs)

    async def page_image(self, session_id: str, page: int, width_px: int) -> bytes:
        """A clean picture of one page of the blank form."""
        session = self._s.store.get(session_id)
        if session.pdf is None:
            raise flow.FlowError("no form chosen yet")
        return await asyncio.to_thread(render_page_png, session.pdf, page, width_px=width_px)

    # --------------------------------------------------------------- the turn ----------

    async def _turn(self, session: Session, utterance: str) -> Reply:
        language = self._language(session)
        phrases = await self._s.agents.phrases(language)
        if not utterance:
            return await self._reply(session, [phrases.not_understood])

        if session.phase is Phase.CHOOSING_FORM:
            return await self._find_form(session, utterance)

        if session.phase in (Phase.COLLECTING, Phase.CORRECTING):
            reply = await self._answering(session, utterance, phrases)
        elif session.phase is Phase.CONFIRMING:
            reply = await self._confirming(session, utterance, phrases)
        elif session.phase is Phase.READBACK:
            reply = await self._readback(session, utterance, phrases)
        else:
            reply = await self._reply(session, [phrases.form_ready])
        return reply

    async def _interpret(
        self,
        session: Session,
        utterance: str,
        step: str,
        field: FormField | None,
        brief: FieldBrief | None,
    ) -> Interpretation | None:
        """Ask the interpreter agent. None if the text must not be sent (it holds a number)."""
        language = self._language(session)
        pending: str | None = None
        if (
            session.candidate is not None
            and field is not None
            and not flow.expects_sensitive(field)
        ):
            pending = session.candidate.heard
        field_list: tuple[str, ...] = ()
        if step == "readback":
            labels: list[str] = []
            for f in flow.fillable(session):
                labels.append((await self._brief(session, f)).label)
            field_list = tuple(labels)
        deps = InterpretDeps(
            language=language.english_name,
            step=step,
            field_label=brief.label if brief else None,
            field_type=field.type.value if field else None,
            options=tuple(brief.option_labels) if brief and field and field.options else (),
            pending=pending,
            field_list=field_list,
            asked=session.last_prompt,
        )
        try:
            return await self._s.agents.interpret(utterance, deps)
        except SensitiveDataError:
            return None
        except ProviderError:
            # The model could not be reached or gave nothing usable. Treat it like an utterance
            # we did not understand: the person is asked to say it again and nothing is lost.
            return None

    async def _answering(self, session: Session, utterance: str, phrases: Phrases) -> Reply:
        field = flow.current_field(session)
        assert field is not None
        brief = await self._brief(session, field)

        if is_code_field(field):
            cap = capture(
                field,
                utterance,
                session.user_language,
                today=self._s.today(),
                is_birth_date=brief.is_birth_date,
            )
            if cap is not None:
                return await self._after_capture(session, field, cap, phrases)

        interp = await self._interpret(session, utterance, "answering", field, brief)
        return await self._act(session, field, brief, interp, phrases)

    async def _confirming(self, session: Session, utterance: str, phrases: Phrases) -> Reply:
        field = flow.current_field(session)
        assert field is not None
        brief = await self._brief(session, field)

        if is_code_field(field):
            cap = capture(
                field,
                utterance,
                session.user_language,
                today=self._s.today(),
                is_birth_date=brief.is_birth_date,
            )
            if cap is not None:  # a corrected number instead of yes/no
                return await self._after_capture(
                    flow.reject_candidate(session), field, cap, phrases
                )

        quick = quick_intent(utterance, session.user_language)
        interp = (
            Interpretation(intent=quick)
            if quick is not None
            else await self._interpret(session, utterance, "confirming", field, brief)
        )
        if interp is None or interp.intent is Intent.UNCLEAR:
            retry = flow.note_failed_attempt(session)
            return await self._confirm_again(retry, field, phrases, prefix=[phrases.not_understood])
        if interp.intent is Intent.YES:
            return await self._continue(flow.accept_candidate(session), [], phrases)
        if interp.intent is Intent.NO:
            return await self._continue(flow.reject_candidate(session), [], phrases)
        # anything else (a new value, a question, skip, back...) abandons this candidate
        return await self._act(flow.reject_candidate(session), field, brief, interp, phrases)

    async def _readback(self, session: Session, utterance: str, phrases: Phrases) -> Reply:
        interp = await self._interpret(session, utterance, "readback", None, None)
        if interp is None or interp.intent is Intent.UNCLEAR:
            return await self._reply(session, [phrases.not_understood, phrases.readback_ask])
        missing = flow.unanswered_required(session)
        intent = interp.intent
        if intent in (Intent.DONE, Intent.YES):
            if missing and not session.warned_blank:
                labels = [(await self._brief(session, f)).label for f in missing]
                warned = session.model_copy(update={"warned_blank": True})
                line = phrases.still_required.format(items=", ".join(labels))
                return await self._reply(warned, [line], last_prompt=line)
            if missing and intent is Intent.YES:  # asked "fill them now?" and said yes
                return await self._continue(
                    flow.begin_correction(session, missing[0].id), [], phrases
                )
            return await self._finish(session, phrases)
        if intent is Intent.NO and missing and session.warned_blank:
            return await self._finish(session, phrases)  # declined to fill the blanks
        if interp.intent is Intent.CHANGE and interp.field_number is not None:
            target = flow.fillable(session)[interp.field_number - 1]
            moved = flow.begin_correction(session, target.id)
            return await self._continue(moved, [], phrases)
        if interp.intent is Intent.NO:
            return await self._reply(session, [phrases.ask_which_field])
        if interp.intent is Intent.QUESTION and interp.question:
            assert session.form is not None
            answer = await self._s.agents.answer_question(
                interp.question,
                session.form,
                None,
                self._language(session),
            )
            lines = [answer, phrases.readback_ask] if answer else [phrases.readback_ask]
            return await self._reply(session, lines)
        return await self._reply(session, [phrases.not_understood, phrases.readback_ask])

    # ------------------------------------------------------------ acting on meaning -----

    async def _act(
        self,
        session: Session,
        field: FormField,
        brief: FieldBrief,
        interp: Interpretation | None,
        phrases: Phrases,
    ) -> Reply:
        if interp is None or interp.intent is Intent.UNCLEAR:
            return await self._failed(session, field, phrases)

        intent = interp.intent
        if intent is Intent.ANSWER:
            return await self._take_answer(session, field, brief, interp, phrases)
        if intent in (Intent.YES, Intent.NO) and field.type is FieldType.TEXT:
            # "Do you have any disability?" is a text box on the form, and "No" is its answer.
            word = phrases.yes_word if intent is Intent.YES else phrases.no_word
            # a yes/no answer is saved straight away: confirming a "no" would only slow things down
            saved = flow.set_candidate(session, word, word, confirm=False)
            return await self._continue(saved, [], phrases)
        if intent in (Intent.YES, Intent.NO) and field.type is FieldType.CHECKBOX:
            value = "yes" if intent is Intent.YES else "no"
            heard = phrases.yes_word if intent is Intent.YES else phrases.no_word
            return await self._continue(flow.set_candidate(session, value, heard), [], phrases)
        if intent is Intent.SKIP:
            return await self._continue(flow.skip_field(session), [phrases.skip_ack], phrases)
        if intent is Intent.REPEAT:
            return await self._continue(session, [], phrases, force_explain=False)
        if intent is Intent.BACK:
            return await self._continue(flow.go_back(session), [], phrases)
        if intent is Intent.QUESTION and interp.question:
            assert session.form is not None
            answer = await self._s.agents.answer_question(
                interp.question,
                session.form,
                field,
                self._language(session),
            )
            return await self._continue(
                session, [answer] if answer else [], phrases, force_explain=False
            )
        return await self._failed(session, field, phrases)

    async def _take_answer(
        self,
        session: Session,
        field: FormField,
        brief: FieldBrief,
        interp: Interpretation,
        phrases: Phrases,
    ) -> Reply:
        if field.options:
            n = interp.option_number
            if n is None or not 1 <= n <= len(field.options):
                return await self._failed(session, field, phrases)
            option = field.options[n - 1]
            labels = brief.option_labels
            heard = labels[n - 1] if len(labels) >= n else option.label
            return await self._continue(
                flow.set_candidate(session, option.label, heard), [], phrases
            )

        value = (interp.value or "").strip()
        result = validate(field.type, value, today=self._s.today())
        if not result.ok or result.value is None:
            return await self._failed(session, field, phrases, reason=result.reason)
        return await self._continue(flow.set_candidate(session, result.value, value), [], phrases)

    async def _after_capture(
        self, session: Session, field: FormField, cap: Captured, phrases: Phrases
    ) -> Reply:
        if cap.ok and cap.value is not None:
            staged = flow.set_candidate(session, cap.value, speakable(field, cap.value))
            return await self._continue(staged, [], phrases)
        return await self._failed(session, field, phrases, reason=cap.reason)

    async def _failed(
        self,
        session: Session,
        field: FormField,
        phrases: Phrases,
        reason: Reason | None = None,
    ) -> Reply:
        retry = flow.note_failed_attempt(session)
        name = _INVALID_LINES.get(reason, "invalid_bad_format") if reason else "not_understood"
        lines = [getattr(phrases, name)]
        if flow.should_offer_skip(retry):
            lines.append(phrases.offer_skip)
        return await self._reply(retry, lines, last_prompt=lines[0])

    # ---------------------------------------------------------- what to say next -------

    async def _continue(
        self,
        session: Session,
        prefix: list[str],
        phrases: Phrases,
        *,
        force_explain: bool = True,
    ) -> Reply:
        """Speak whatever the state machine says comes next, after `prefix`."""
        lines = list(prefix)
        if session.phase in (Phase.COLLECTING, Phase.CORRECTING):
            field = flow.current_field(session)
            assert field is not None
            brief = await self._brief(session, field)
            explained = session.explained
            if brief.explanation and field.id not in explained and force_explain:
                lines.append(brief.explanation)
                explained = explained | {field.id}
            question = brief.question
            if field.options and brief.option_labels:
                question = f"{question} {phrases.options_intro} {', '.join(brief.option_labels)}"
            lines.append(question)
            session = session.model_copy(update={"explained": explained})
            return await self._reply(session, lines, last_prompt=question)

        if session.phase is Phase.CONFIRMING:
            return await self._confirm_again(session, None, phrases, prefix=lines)

        if session.phase is Phase.READBACK:
            lines += await self._readback_lines(session, phrases)
            return await self._reply(session, lines, last_prompt=phrases.readback_ask)

        return await self._reply(session, lines)

    async def _confirm_again(
        self, session: Session, field: FormField | None, phrases: Phrases, *, prefix: list[str]
    ) -> Reply:
        field = field or flow.current_field(session)
        assert field is not None
        assert session.candidate is not None
        spoken = (
            speakable(field, session.candidate.value)
            if flow.expects_sensitive(field)
            else session.candidate.heard
        )
        line = phrases.confirm_value.format(value=spoken)
        return await self._reply(session, [*prefix, line], last_prompt=line)

    async def _readback_lines(self, session: Session, phrases: Phrases) -> list[str]:
        lines = [phrases.readback_intro]
        for field, answer in flow.readback_items(session):
            label = (await self._brief(session, field)).label
            if answer is None:
                lines.append(phrases.readback_blank.format(label=label))
            else:
                lines.append(phrases.readback_item.format(label=label, value=answer.heard))
        lines.append(phrases.readback_ask)
        return lines

    # --------------------------------------------------------------------- finishing ---

    async def _finish(self, session: Session, phrases: Phrases) -> Reply:
        assert session.form is not None
        assert session.pdf is not None
        pdf, attention = await self._build_pdf(session)
        lines: list[str] = []
        docs: list[str] = []
        for field in flow.fillable(session):
            if field.id in session.answers:
                for doc in (await self._brief(session, field)).documents:
                    if doc not in docs:
                        docs.append(doc)
        if docs:
            lines.append(phrases.documents_intro.format(items=", ".join(docs)))
        lines.append(phrases.form_ready)
        done = flow.finish(session)
        pages = await asyncio.to_thread(render_pages_jpeg, pdf)
        reply = await self._reply(done, lines, pdf=pdf, result_pages=pages, attention=attention)
        self.wipe(session.id)  # the session ends here; nothing of it is kept
        return reply

    async def _build_pdf(self, session: Session) -> tuple[bytes, list[str]]:
        form = session.form
        assert form is not None
        assert session.pdf is not None
        user = self._language(session)
        form_language = self._form_language(session)
        english = self._s.registry.get("en")
        fields = {f.id: f for f in form.fields}

        async def prepare(field_id: str, answer: Answer) -> tuple[str, PreparedFill]:
            prepared = await prepare_fill(
                fields[field_id],
                answer.value,
                user=user,
                form=form_language,
                english=english,
                transliterator=self._s.text,
                translator=self._s.text,
            )
            return field_id, prepared

        prepared = await asyncio.gather(*(prepare(i, a) for i, a in session.answers.items()))
        fills: dict[str, FieldFill] = {i: p.fill for i, p in prepared}
        attention = [fields[i].label for i, p in prepared if p.converted and not p.confident]
        result = await asyncio.to_thread(fill_form, session.pdf, form, fills)
        attention += [fields[w.field_id].label for w in result.warnings if w.field_id in fields]
        return result.pdf, attention
