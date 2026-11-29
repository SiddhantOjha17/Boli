"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from sunke.config.languages import get_registry


class LanguageOut(BaseModel):
    id: str
    name: str
    english_name: str
    status: str


class HealthOut(BaseModel):
    status: str


def create_app() -> FastAPI:
    app = FastAPI(title="SunKe API", version="0.1.0")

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

    return app


app = create_app()
