"""Where every field sits on the form and how far the person has got: the data the browser needs
to draw its own highlights over a crisp page image.

Boxes are normalised to 0-1 of the page size, so they place correctly at any zoom or screen size.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict

from boli.forms.schema import BBox, FormField
from boli.session import flow
from boli.session.narration import FieldBrief
from boli.session.state import Session

Status = Literal["current", "answered", "todo", "skipped", "office"]


class LayoutBox(BaseModel):
    model_config = ConfigDict(frozen=True)

    x: float
    y: float
    w: float
    h: float


class LayoutPage(BaseModel):
    model_config = ConfigDict(frozen=True)

    width: float  # points
    height: float


class LayoutField(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    title: str  # the field's name in the person's language
    page: int
    boxes: tuple[LayoutBox, ...]
    status: Status
    answer: str | None = None  # what the person wrote, for the "so far" list
    comb: int | None = None  # number of single-character boxes, if the box is a row of them


class Layout(BaseModel):
    model_config = ConfigDict(frozen=True)

    form_title: str
    pages: tuple[LayoutPage, ...]
    fields: tuple[LayoutField, ...]
    current: str | None


def normalise(box: BBox, width: float, height: float) -> LayoutBox:
    return LayoutBox(
        x=box.x0 / width, y=box.y0 / height, w=box.width / width, h=box.height / height
    )


def _boxes(field: FormField) -> list[BBox]:
    return ([field.bbox] if field.bbox else []) + [o.bbox for o in field.options if o.bbox]


def build_layout(session: Session, briefs: Mapping[str, FieldBrief]) -> Layout:
    form = session.form
    if form is None:
        raise flow.FlowError("no form chosen yet")
    current = flow.current_field(session)
    fields: list[LayoutField] = []
    for field in form.fields:
        boxes = _boxes(field)
        if not boxes:
            continue
        page = form.pages[field.page]
        if not field.fillable:
            status: Status = "office"
        elif current is not None and field.id == current.id:
            status = "current"
        elif field.id in session.answers:
            status = "answered"
        elif field.id in session.skipped:
            status = "skipped"
        else:
            status = "todo"
        answer = session.answers.get(field.id)
        brief = briefs.get(field.id)
        fields.append(
            LayoutField(
                id=field.id,
                title=brief.label if brief else field.label,
                page=field.page,
                boxes=tuple(normalise(b, page.width, page.height) for b in boxes),
                status=status,
                answer=answer.heard if answer else None,
                comb=field.comb,
            )
        )
    return Layout(
        form_title=form.title,
        pages=tuple(LayoutPage(width=p.width, height=p.height) for p in form.pages),
        fields=tuple(fields),
        current=current.id if current else None,
    )
