"""The form schema: everything the agent needs to know about a form, extracted once and cached.

Coordinates are PDF points with the origin at the top-left of the page (PyMuPDF's convention),
so a box can be drawn directly with the same library that reads the page.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from sunke.forms.field_types import FieldType

SkipReason = Literal["office_use", "signature", "photo"]
FormSource = Literal["acroform", "vision"]


class BBox(BaseModel):
    model_config = ConfigDict(frozen=True)

    x0: float
    y0: float
    x1: float
    y1: float

    @model_validator(mode="after")
    def _ordered(self) -> BBox:
        if self.x1 <= self.x0 or self.y1 <= self.y0:
            raise ValueError(f"empty or inverted box: {self}")
        return self

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def area(self) -> float:
        return self.width * self.height

    def iou(self, other: BBox) -> float:
        """Intersection over union, 0 (disjoint) to 1 (identical)."""
        ix = max(0.0, min(self.x1, other.x1) - max(self.x0, other.x0))
        iy = max(0.0, min(self.y1, other.y1) - max(self.y0, other.y0))
        inter = ix * iy
        union = self.area + other.area - inter
        return inter / union if union > 0 else 0.0

    def contains_point(self, x: float, y: float) -> bool:
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1

    @classmethod
    def from_normalized(
        cls,
        box: tuple[float, float, float, float],
        width: float,
        height: float,
        scale: float = 1000.0,
    ) -> BBox:
        """Convert a box in 0..`scale` page-relative units to points on a page of this size."""
        x0, y0, x1, y1 = box
        return cls(
            x0=x0 / scale * width,
            y0=y0 / scale * height,
            x1=x1 / scale * width,
            y1=y1 / scale * height,
        )


class Option(BaseModel):
    """One choice of a radio group, select list or tick-box set."""

    model_config = ConfigDict(frozen=True)

    label: str
    value: str  # what to write/tick; for AcroForm radios this is the widget's "on" state
    bbox: BBox | None = None  # where to tick it, when it has its own box


class FormField(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    label: str  # exactly as printed on the form, in the form's own script
    type: FieldType
    page: int = Field(ge=0)  # zero-based
    bbox: BBox | None  # the area to write in; None for tick-box groups whose boxes are in options
    options: tuple[Option, ...] = ()
    required: bool = True
    section: str | None = None
    max_length: int | None = Field(default=None, ge=1)
    comb: int | None = Field(default=None, ge=1)  # number of single-character boxes, if boxed
    multiline: bool = False
    skip_reason: SkipReason | None = None  # office use / signature / photo: we never fill these
    acro_name: str | None = None  # the PDF widget name when the form is fillable

    @property
    def fillable(self) -> bool:
        return self.skip_reason is None


class PageInfo(BaseModel):
    model_config = ConfigDict(frozen=True)

    width: float
    height: float


class FormSchema(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str  # content hash of the source file
    title: str
    purpose: str  # one English sentence, used to match what a user asks for
    language: str  # language id of the form's own text, e.g. "hi"
    source: FormSource
    pages: tuple[PageInfo, ...]
    fields: tuple[FormField, ...]

    @model_validator(mode="after")
    def _consistent(self) -> FormSchema:
        ids = [f.id for f in self.fields]
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            raise ValueError(f"duplicate field ids: {duplicates}")
        for f in self.fields:
            if f.page >= len(self.pages):
                raise ValueError(
                    f"field {f.id} is on page {f.page} but the form has {len(self.pages)}"
                )
        return self

    def fillable_fields(self) -> tuple[FormField, ...]:
        return tuple(f for f in self.fields if f.fillable)

    def field(self, field_id: str) -> FormField:
        for f in self.fields:
            if f.id == field_id:
                return f
        raise KeyError(field_id)


def slugify(label: str, limit: int = 40) -> str:
    """A short ASCII-safe id fragment from a label in any script."""
    text = unicodedata.normalize("NFKD", label)
    ascii_part = re.sub(r"[^a-z0-9]+", "-", text.encode("ascii", "ignore").decode().lower()).strip(
        "-"
    )
    return (ascii_part or "field")[:limit]
