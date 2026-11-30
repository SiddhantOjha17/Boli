"""Read any form into a FormSchema: cache first, then fillable-PDF parser, then vision."""

from __future__ import annotations

from boli.adapters.llm.base import LLM
from boli.forms.acroform import parse_acroform
from boli.forms.ingest import to_pdf
from boli.forms.pdfio import content_hash
from boli.forms.schema import FormSchema
from boli.forms.store import FormStore
from boli.forms.vision import extract_form


class VisionUnavailableError(RuntimeError):
    """A form needs the vision model but no LLM was configured."""


class FormReader:
    def __init__(self, store: FormStore, llm: LLM | None, vision_model: str) -> None:
        self._store = store
        self._llm = llm
        self._vision_model = vision_model

    async def read(self, upload: bytes) -> FormSchema:
        pdf = to_pdf(upload)
        form_id = content_hash(pdf)

        cached = await self._store.get(form_id)
        if cached is not None:
            return cached

        schema = parse_acroform(pdf)  # exact and free, when the PDF is fillable
        if schema is None:
            if self._llm is None:
                raise VisionUnavailableError(
                    "this form needs the vision model, which is not set up"
                )
            schema = await extract_form(self._llm, self._vision_model, pdf)

        await self._store.put(schema)
        return schema
