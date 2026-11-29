"""Conversation state. Immutable: every step returns a new Session, so transitions are pure."""

from __future__ import annotations

import time
import uuid
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from sunke.forms.schema import FormSchema


class Phase(StrEnum):
    CHOOSING_FORM = "choosing_form"
    COLLECTING = "collecting"  # asking the current field
    CONFIRMING = "confirming"  # waiting for yes/no on a value just heard
    READBACK = "readback"  # reading everything back
    CORRECTING = "correcting"  # re-asking one field chosen during read-back
    DONE = "done"


class Answer(BaseModel):
    model_config = ConfigDict(frozen=True)

    value: str  # validated, canonical (digits only, ISO date, option label, ...)
    heard: str  # what the person said, in their own words, for reading back to them


class Candidate(BaseModel):
    """A value just heard and validated, waiting for the person to say yes or no."""

    model_config = ConfigDict(frozen=True)

    field_id: str
    value: str
    heard: str


class Session(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    user_language: str  # language id the person speaks and hears
    phase: Phase = Phase.CHOOSING_FORM
    form: FormSchema | None = None
    answers: dict[str, Answer] = Field(default_factory=lambda: {})
    skipped: frozenset[str] = frozenset()
    index: int = 0  # position among the fillable fields
    candidate: Candidate | None = None
    correcting: str | None = None  # field id being re-asked during read-back
    retries: int = 0  # consecutive failed attempts at the current field
    explained: frozenset[str] = frozenset()  # fields whose explanation was already spoken
    warned_blank: bool = False  # already told them required boxes are empty
    last_prompt: str | None = None  # the last question spoken, given to the STT as context
    pdf: bytes | None = Field(default=None, exclude=True, repr=False)  # the blank form, in memory
    created_at: float = Field(default_factory=time.time)
    touched_at: float = Field(default_factory=time.time)

    def touch(self) -> Session:
        return self.model_copy(update={"touched_at": time.time()})
