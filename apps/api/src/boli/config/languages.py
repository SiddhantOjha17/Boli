"""Typed access to the language registry (`languages.yaml`)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

REGISTRY_PATH = Path(__file__).with_name("languages.yaml")


class UnknownLanguageError(KeyError):
    """Raised when a language id is not in the registry."""


class Language(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    name: str  # the language's name in its own script
    english_name: str
    script: str  # Unicode script name, e.g. DEVANAGARI, TAMIL, LATIN
    sarvam_code: str
    wispr_code: str | None
    tts: bool
    stt_sarvam: bool
    status: Literal["confirmed", "to_test"]

    @property
    def wispr_supported(self) -> bool:
        return self.wispr_code is not None


class LanguageRegistry(BaseModel):
    model_config = ConfigDict(frozen=True)

    languages: tuple[Language, ...]

    @model_validator(mode="after")
    def _ids_are_unique(self) -> LanguageRegistry:
        ids = [lang.id for lang in self.languages]
        duplicates = {i for i in ids if ids.count(i) > 1}
        if duplicates:
            raise ValueError(f"duplicate language ids: {sorted(duplicates)}")
        return self

    def get(self, language_id: str) -> Language:
        for lang in self.languages:
            if lang.id == language_id:
                return lang
        raise UnknownLanguageError(language_id)

    def speakable(self) -> tuple[Language, ...]:
        """Languages we can both understand and speak back (the minimum for a conversation)."""
        return tuple(lang for lang in self.languages if lang.tts and lang.stt_sarvam)


def load_registry(path: Path = REGISTRY_PATH) -> LanguageRegistry:
    with path.open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return LanguageRegistry.model_validate(raw)


@lru_cache
def get_registry() -> LanguageRegistry:
    return load_registry()
