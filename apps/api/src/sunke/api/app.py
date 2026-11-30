"""FastAPI application: a thin HTTP layer over the conversation engine."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from sunke.adapters.errors import AudioFormatError, ProviderError
from sunke.api.schemas import (
    ChooseFormRequest,
    FormSummary,
    LanguageOut,
    ReplyOut,
    StartRequest,
    StartResponse,
    TextRequest,
)
from sunke.api.wiring import build_engine, build_services
from sunke.audio import require_speech_wav
from sunke.config.languages import UnknownLanguageError, get_registry
from sunke.forms.pdfio import PdfError
from sunke.forms.reader import VisionUnavailableError
from sunke.privacy import RedactingFormatter
from sunke.session.engine import ConversationEngine, Services
from sunke.session.flow import FlowError
from sunke.session.store import UnknownSessionError

log = logging.getLogger("sunke.api")
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_AUDIO_BYTES = 2 * 1024 * 1024


class HealthOut(BaseModel):
    status: str


def get_engine(request: Request) -> ConversationEngine:
    engine: ConversationEngine = request.app.state.engine
    return engine


Engine = Annotated[ConversationEngine, Depends(get_engine)]


def configure_logging() -> None:
    """Send the app's own logs to the console, with numbers, PANs and emails scrubbed."""
    logger = logging.getLogger("sunke")
    if any(isinstance(h.formatter, RedactingFormatter) for h in logger.handlers):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(RedactingFormatter("%(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def create_app(services: Services | None = None) -> FastAPI:
    """`services` lets tests (and scripts) supply a ready stack; otherwise it is built from the
    environment at startup."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        configure_logging()
        app.state.services = services or await build_services()
        app.state.engine = build_engine(app.state.services)
        yield

    app = FastAPI(title="SunKe API", version="0.1.0", lifespan=lifespan)

    # ---- error mapping: every failure the person could cause or recover from -----------------

    def problem(status: int, message: str) -> JSONResponse:
        return JSONResponse(status_code=status, content={"detail": message})

    @app.exception_handler(UnknownSessionError)
    async def _unknown_session(_: Request, exc: UnknownSessionError) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        return problem(404, "session not found or expired")

    @app.exception_handler(UnknownLanguageError)
    async def _unknown_language(_: Request, exc: UnknownLanguageError) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        return problem(422, f"unknown language {exc}")

    @app.exception_handler(PdfError)
    async def _bad_file(_: Request, exc: PdfError) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        return problem(400, str(exc))

    @app.exception_handler(AudioFormatError)
    async def _bad_audio(_: Request, exc: AudioFormatError) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        return problem(400, str(exc))

    @app.exception_handler(FlowError)
    async def _bad_state(_: Request, exc: FlowError) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        return problem(409, str(exc))

    @app.exception_handler(VisionUnavailableError)
    async def _no_vision(_: Request, exc: VisionUnavailableError) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        return problem(503, str(exc))

    @app.exception_handler(ProviderError)
    async def _provider(_: Request, exc: ProviderError) -> JSONResponse:  # pyright: ignore[reportUnusedFunction]
        # A speech, translation or model service failed: say so without leaking its details to the
        # person, but record the cause for whoever runs the server.
        cause = exc.__cause__
        log.warning(
            "provider failure: %s status=%s cause=%s",
            exc.provider,
            exc.status,
            type(cause).__name__ if cause else None,
        )
        return problem(502, f"a service we depend on ({exc.provider}) failed; please try again")

    # ---- routes -------------------------------------------------------------------------------

    @app.get("/health", response_model=HealthOut)
    def health() -> HealthOut:  # pyright: ignore[reportUnusedFunction]
        return HealthOut(status="ok")

    @app.get("/languages", response_model=list[LanguageOut])
    def languages() -> list[LanguageOut]:  # pyright: ignore[reportUnusedFunction]
        return [
            LanguageOut(
                id=lang.id, name=lang.name, english_name=lang.english_name, status=lang.status
            )
            for lang in get_registry().speakable()
        ]

    @app.get("/library", response_model=list[FormSummary])
    async def library(request: Request) -> list[FormSummary]:  # pyright: ignore[reportUnusedFunction]
        forms = await request.app.state.services.forms.library()
        return [
            FormSummary(id=f.id, title=f.title, purpose=f.purpose, language=f.language)
            for f in forms
        ]

    @app.post("/sessions", response_model=StartResponse)
    async def start(body: StartRequest, engine: Engine) -> StartResponse:  # pyright: ignore[reportUnusedFunction]
        session, reply = await engine.start(body.language)
        return StartResponse(session_id=session.id, reply=ReplyOut.from_reply(reply))

    @app.post("/sessions/{session_id}/need", response_model=ReplyOut)
    async def need(session_id: str, body: TextRequest, engine: Engine) -> ReplyOut:  # pyright: ignore[reportUnusedFunction]
        return ReplyOut.from_reply(await engine.route_need(session_id, body.text))

    @app.post("/sessions/{session_id}/form", response_model=ReplyOut)
    async def choose(session_id: str, body: ChooseFormRequest, engine: Engine) -> ReplyOut:  # pyright: ignore[reportUnusedFunction]
        try:
            return ReplyOut.from_reply(await engine.choose_form(session_id, body.form_id))
        except KeyError as exc:
            raise HTTPException(404, "no such form in the library") from exc

    @app.post("/sessions/{session_id}/upload", response_model=ReplyOut)
    async def upload(  # pyright: ignore[reportUnusedFunction]
        session_id: str, engine: Engine, file: Annotated[UploadFile, File()]
    ) -> ReplyOut:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "file is too large")
        return ReplyOut.from_reply(await engine.upload_form(session_id, data))

    @app.post("/sessions/{session_id}/say", response_model=ReplyOut)
    async def say(session_id: str, body: TextRequest, engine: Engine) -> ReplyOut:  # pyright: ignore[reportUnusedFunction]
        return ReplyOut.from_reply(await engine.say(session_id, body.text))

    @app.post("/sessions/{session_id}/hear", response_model=ReplyOut)
    async def hear(session_id: str, request: Request, engine: Engine) -> ReplyOut:  # pyright: ignore[reportUnusedFunction]
        """The body is the recorded answer: 16 kHz mono 16-bit WAV (`Content-Type: audio/wav`)."""
        wav = await request.body()
        if len(wav) > MAX_AUDIO_BYTES:
            raise HTTPException(413, "recording is too long")
        require_speech_wav(wav)
        return ReplyOut.from_reply(await engine.hear(session_id, wav))

    @app.get("/sessions/{session_id}/view", response_class=Response)
    async def view(session_id: str, field_id: str, engine: Engine) -> Response:  # pyright: ignore[reportUnusedFunction]
        """A PNG of the form around one field with that spot highlighted."""
        try:
            png = await engine.field_view(session_id, field_id)
        except KeyError as exc:
            raise HTTPException(404, "no such field") from exc
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        return Response(content=png, media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.delete("/sessions/{session_id}", status_code=204)
    def end(session_id: str, engine: Engine) -> Response:  # pyright: ignore[reportUnusedFunction]
        engine.wipe(session_id)
        return Response(status_code=204)

    return app


app = create_app()
