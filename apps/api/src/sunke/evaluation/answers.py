"""Loader for fixtures/audio/answers.yaml (the spoken-answer test set)."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from sunke.config.settings import REPO_ROOT
from sunke.evaluation.scoring import (
    AnswerKind,
    date_matches,
    digits_in_order,
    score_text,
)

ANSWERS_PATH = REPO_ROOT / "fixtures" / "audio" / "answers.yaml"
ALL_KINDS: tuple[AnswerKind, ...] = ("name", "village", "date", "number", "yes", "no")


class Say(BaseModel):
    model_config = ConfigDict(frozen=True)

    say: str


class Expected(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: str
    digits: str | list[str]


class AnswerSet(BaseModel):
    model_config = ConfigDict(frozen=True)

    answers: dict[str, dict[str, Say]]
    expected: dict[str, Expected]

    def text_for(self, language_id: str, kind: AnswerKind) -> str:
        return self.answers[language_id][kind].say

    def language_ids(self) -> list[str]:
        return list(self.answers)

    def score(self, language_id: str, kind: AnswerKind, transcript: str) -> float:
        """Score a transcript from 0.0 to 1.0 for how well it captures what was said."""
        if kind in ("date", "number"):
            expected = self.expected[kind]
            if kind == "number":
                assert isinstance(expected.digits, str)
                return 1.0 if digits_in_order(expected.digits, transcript) else 0.0
            assert isinstance(expected.digits, list)
            return 1.0 if date_matches(expected.digits, transcript) else 0.0
        return score_text(self.text_for(language_id, kind), transcript)


def load_answers(path: Path = ANSWERS_PATH) -> AnswerSet:
    with path.open(encoding="utf-8") as fh:
        return AnswerSet.model_validate(yaml.safe_load(fh))
