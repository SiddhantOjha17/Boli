"""Request and response shapes of the HTTP API. The web app's TypeScript types are generated
from these (via the OpenAPI document), so they are the single source of truth."""

from __future__ import annotations

import base64

from pydantic import BaseModel, Field

from boli.session.engine import ReadbackItem, Reply
from boli.session.state import Phase


class LanguageOut(BaseModel):
    id: str
    name: str  # in its own script
    english_name: str
    status: str


class FormSummary(BaseModel):
    id: str
    title: str
    purpose: str
    language: str


class Progress(BaseModel):
    done: int
    total: int


class ReplyOut(BaseModel):
    lines: list[str] = Field(description="What the assistant says, in the person's language")
    audio_base64: list[str] = Field(description="The same, spoken: WAV clips to play in order")
    phase: Phase
    field_id: str | None
    field_label: str | None
    form_title: str | None
    items: list[ReadbackItem]
    progress: Progress
    pdf_base64: str | None = Field(description="The finished form, only in the last reply")
    result_pages_base64: list[str] = Field(
        description="The finished form as one JPEG per page, only in the last reply"
    )
    attention: list[str] = Field(description="Fields to double-check on the printed form")

    @classmethod
    def from_reply(cls, reply: Reply) -> ReplyOut:
        return cls(
            lines=reply.lines,
            audio_base64=[base64.b64encode(a).decode("ascii") for a in reply.audio],
            phase=reply.phase,
            field_id=reply.field_id,
            field_label=reply.field_label,
            form_title=reply.form_title,
            items=reply.items,
            progress=Progress(done=reply.progress[0], total=reply.progress[1]),
            pdf_base64=base64.b64encode(reply.pdf).decode("ascii") if reply.pdf else None,
            result_pages_base64=[base64.b64encode(p).decode("ascii") for p in reply.result_pages],
            attention=reply.attention,
        )


class StartRequest(BaseModel):
    language: str = Field(description="Language id, from GET /languages")
    speak: bool = Field(default=True, description="False skips the spoken audio (saves credits)")


class StartResponse(BaseModel):
    session_id: str
    reply: ReplyOut


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    speak: bool = Field(default=True, description="False skips the spoken audio")


class ChooseFormRequest(BaseModel):
    form_id: str
    speak: bool = True


class ChangeFieldRequest(BaseModel):
    field_id: str
    speak: bool = True
