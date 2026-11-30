"""FastAPI application: a thin HTTP layer over the conversation engine."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from boli.adapters.errors import ProviderError
from boli.api.schemas import (
    ChangeFieldRequest,
    ChooseFormRequest,
    FormSummary,
    LanguageOut,
    ReplyOut,
    StartRequest,
    StartResponse,
    TextRequest,
)
from boli.api.wiring import build_engine, build_services, missing_keys
from boli.config.languages import UnknownLanguageError, get_registry
from boli.config.settings import Settings
from boli.forms.pdfio import PdfError
from boli.forms.reader import VisionUnavailableError
from boli.pdf.preview import NoSuchPageError
from boli.privacy import RedactingFormatter
from boli.session import flow
from boli.session.engine import ConversationEngine, Services, UnknownFormError
from boli.session.flow import FlowError
from boli.session.layout import Layout
from boli.session.store import UnknownSessionError

log = logging.getLogger("boli.api")
MAX_UPLOAD_BYTES = 15 * 1024 * 1024


class HealthOut(BaseModel):
    status: str
    keys_set: bool  # False when an API key is missing: the screens work, the conversation does not
    missing_keys: list[str]


def keys_message(missing: list[str]) -> str:
    many = len(missing) > 1
    return (
        f"Boli is running, but {'these keys are' if many else 'this key is'} not set: "
        f"{', '.join(missing)}. Add {'them' if many else 'it'} to a .env file "
        "(see .env.example) and restart."
    )


def get_engine(request: Request) -> ConversationEngine:
    engine: ConversationEngine | None = request.app.state.engine
    if engine is None:
        raise HTTPException(503, keys_message(request.app.state.missing_keys))
    return engine


Engine = Annotated[ConversationEngine, Depends(get_engine)]


def configure_logging() -> None:
    """Send the app's own logs to the console, with numbers, PANs and emails scrubbed."""
    logger = logging.getLogger("boli")
    if any(isinstance(h.formatter, RedactingFormatter) for h in logger.handlers):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(RedactingFormatter("%(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def create_app(services: Services | None = None, settings: Settings | None = None) -> FastAPI:
    """`services` lets tests (and scripts) supply a ready stack; otherwise it is built from the
    environment at startup. Without the API keys the app still starts (and shows its screens);
    anything that needs a key answers with a plain "key not set" message."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        configure_logging()
        missing = [] if services else missing_keys(settings)
        app.state.missing_keys = missing
        if missing:
            log.warning("starting without keys: %s", ", ".join(missing))
            app.state.services = None
            app.state.engine = None
        else:
            app.state.services = services or await build_services(settings)
            app.state.engine = build_engine(app.state.services)
        yield

    app = FastAPI(title="Boli API", version="0.1.0", lifespan=lifespan)
    app.state.missing_keys = []  # set properly at startup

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
    def health(request: Request) -> HealthOut:  # pyright: ignore[reportUnusedFunction]
        missing: list[str] = request.app.state.missing_keys
        return HealthOut(status="ok", keys_set=not missing, missing_keys=missing)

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
        if request.app.state.services is None:
            return []
        forms = await request.app.state.services.forms.library()
        return [
            FormSummary(id=f.id, title=f.title, purpose=f.purpose, language=f.language)
            for f in forms
        ]

    @app.post("/sessions", response_model=StartResponse)
    async def start(body: StartRequest, engine: Engine) -> StartResponse:  # pyright: ignore[reportUnusedFunction]
        session, reply = await engine.start(body.language, speak=body.speak)
        return StartResponse(session_id=session.id, reply=ReplyOut.from_reply(reply))

    @app.post("/sessions/{session_id}/need", response_model=ReplyOut)
    async def need(session_id: str, body: TextRequest, engine: Engine) -> ReplyOut:  # pyright: ignore[reportUnusedFunction]
        return ReplyOut.from_reply(await engine.route_need(session_id, body.text, speak=body.speak))

    @app.post("/sessions/{session_id}/form", response_model=ReplyOut)
    async def choose(session_id: str, body: ChooseFormRequest, engine: Engine) -> ReplyOut:  # pyright: ignore[reportUnusedFunction]
        try:
            return ReplyOut.from_reply(
                await engine.choose_form(session_id, body.form_id, speak=body.speak)
            )
        except UnknownFormError as exc:
            raise HTTPException(404, "no such form in the library") from exc

    @app.post("/sessions/{session_id}/upload", response_model=ReplyOut)
    async def upload(  # pyright: ignore[reportUnusedFunction]
        session_id: str,
        engine: Engine,
        file: Annotated[UploadFile, File()],
        speak: bool = True,
    ) -> ReplyOut:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "file is too large")
        return ReplyOut.from_reply(await engine.upload_form(session_id, data, speak=speak))

    @app.post("/sessions/{session_id}/say", response_model=ReplyOut)
    async def say(session_id: str, body: TextRequest, engine: Engine) -> ReplyOut:  # pyright: ignore[reportUnusedFunction]
        return ReplyOut.from_reply(await engine.say(session_id, body.text, speak=body.speak))

    @app.post("/sessions/{session_id}/change", response_model=ReplyOut)
    async def change(session_id: str, body: ChangeFieldRequest, engine: Engine) -> ReplyOut:  # pyright: ignore[reportUnusedFunction]
        """From the review: ask one field again."""
        try:
            reply = await engine.change_field(session_id, body.field_id, speak=body.speak)
        except flow.FlowError as exc:
            raise HTTPException(409, str(exc)) from exc
        return ReplyOut.from_reply(reply)

    @app.get("/sessions/{session_id}/layout", response_model=Layout)
    async def layout(session_id: str, engine: Engine) -> Layout:  # pyright: ignore[reportUnusedFunction]
        """Every field's place on the form (normalised 0-1) and its status, for the viewer."""
        return await engine.layout(session_id)

    @app.get("/sessions/{session_id}/pages/{page}.png", response_class=Response)
    async def page_image(  # pyright: ignore[reportUnusedFunction]
        session_id: str, page: int, engine: Engine, width: int = 1400
    ) -> Response:
        """A clean picture of one page of the blank form."""
        try:
            png = await engine.page_image(session_id, page, width)
        except NoSuchPageError as exc:
            raise HTTPException(404, "no such page") from exc
        return Response(
            content=png, media_type="image/png", headers={"Cache-Control": "private, max-age=600"}
        )

    @app.delete("/sessions/{session_id}", status_code=204)
    def end(session_id: str, engine: Engine) -> Response:  # pyright: ignore[reportUnusedFunction]
        engine.wipe(session_id)
        return Response(status_code=204)

    return app


app = create_app()
