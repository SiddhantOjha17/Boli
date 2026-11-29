"""Scoring a form extraction against hand-labeled ground truth (M3.8). Pure functions."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from sunke.config.settings import REPO_ROOT
from sunke.evaluation.scoring import char_error_rate
from sunke.forms.schema import FormField, FormSchema

EXPECTED_DIR = REPO_ROOT / "fixtures" / "forms" / "expected"
POINT_TOLERANCE_PT = 2.0


class ExpectedField(BaseModel):
    model_config = ConfigDict(frozen=True)

    label: str
    type: list[str]  # accepted semantic types
    at: tuple[float, float]  # a point inside the answer area, in PDF points
    page: int = 0


class ExpectedForm(BaseModel):
    model_config = ConfigDict(frozen=True)

    form: str
    fields: list[ExpectedField]


def load_expected(path: Path) -> ExpectedForm:
    return ExpectedForm.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


@dataclass(frozen=True)
class FieldResult:
    expected: ExpectedField
    found: FormField | None  # the extracted field whose answer area contains the point
    type_ok: bool
    label_similarity: float  # 1 - character error rate, 0 if not found


@dataclass(frozen=True)
class FormScore:
    results: tuple[FieldResult, ...]

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def position_recall(self) -> float:
        """Share of expected fields whose answer point lies inside an extracted answer area."""
        return sum(r.found is not None for r in self.results) / self.total

    @property
    def type_accuracy(self) -> float:
        """Share of expected fields found AND given an acceptable type."""
        return sum(r.type_ok for r in self.results) / self.total

    @property
    def mean_label_similarity(self) -> float:
        return sum(r.label_similarity for r in self.results) / self.total

    def misses(self) -> list[str]:
        out: list[str] = []
        for r in self.results:
            if r.found is None:
                out.append(f"not found: {r.expected.label!r} at {r.expected.at}")
            elif not r.type_ok:
                out.append(
                    f"wrong type: {r.expected.label!r} is {r.found.type.value}, "
                    f"wanted {r.expected.type}"
                )
        return out


def _covering(schema: FormSchema, expected: ExpectedField) -> FormField | None:
    x, y = expected.at
    best: tuple[float, FormField] | None = None
    for f in schema.fillable_fields():
        if f.page != expected.page:
            continue
        boxes = ([f.bbox] if f.bbox else []) + [o.bbox for o in f.options if o.bbox]
        for b in boxes:
            inside = (
                b.x0 - POINT_TOLERANCE_PT <= x <= b.x1 + POINT_TOLERANCE_PT
                and b.y0 - POINT_TOLERANCE_PT <= y <= b.y1 + POINT_TOLERANCE_PT
            )
            if inside and (best is None or b.area < best[0]):
                best = (b.area, f)  # the tightest box wins over a big enclosing one
    return best[1] if best else None


def score_form(schema: FormSchema, expected: ExpectedForm) -> FormScore:
    results: list[FieldResult] = []
    for exp in expected.fields:
        found = _covering(schema, exp)
        if found is None:
            results.append(FieldResult(exp, None, False, 0.0))
            continue
        similarity = max(0.0, 1.0 - char_error_rate(exp.label, found.label))
        results.append(FieldResult(exp, found, found.type.value in exp.type, similarity))
    return FormScore(tuple(results))
