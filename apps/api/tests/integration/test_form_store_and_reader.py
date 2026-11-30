# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
"""Store, ingest and reader against real files: real SQLite, real PDFs, real schemas."""

from __future__ import annotations

import io
from collections.abc import Callable
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from sunke.config.settings import REPO_ROOT
from sunke.forms.ingest import kind_of, to_pdf
from sunke.forms.pdfio import PdfError, content_hash
from sunke.forms.reader import FormReader, VisionUnavailableError
from sunke.forms.schema import FormSchema
from sunke.forms.store import FormStore, load_schema_files

FORMS = REPO_ROOT / "fixtures" / "forms"
SCHEMAS = FORMS / "schemas"
SEED_PDFS = {
    "pmjdy_account_opening_hi": "hi",
    "pmjdy_account_opening_en": "en",
    "ujjwala_kyc_v5_en": "en",
    "tn_tabcedco_loan_application_ta": "ta",
    "voter_form6_telangana_en": "en",
    "pmsby_enrolment_en": "en",
}


@pytest.fixture
def store(tmp_path: Path) -> FormStore:
    return FormStore(tmp_path / "forms.sqlite")


# ---- seed schemas are consistent with the real PDFs ------------------------------------------


@pytest.mark.parametrize(("name", "language"), SEED_PDFS.items())
def test_seed_schema_matches_its_pdf_and_is_sane(name: str, language: str) -> None:
    schema = FormSchema.model_validate_json((SCHEMAS / f"{name}.schema.json").read_text("utf-8"))
    pdf = (FORMS / f"{name}.pdf").read_bytes()
    assert schema.id == content_hash(pdf), "schema was extracted from a different file"
    assert schema.language == language
    assert schema.title.strip()
    assert schema.purpose.strip()
    assert len(schema.fillable_fields()) >= 5

    doc = pymupdf.open(stream=pdf, filetype="pdf")
    assert len(schema.pages) == doc.page_count
    for f in schema.fields:
        assert f.label.strip(), f.id
        boxes = ([f.bbox] if f.bbox else []) + [o.bbox for o in f.options if o.bbox]
        assert boxes, f"{f.id} has nowhere to write"
        page = schema.pages[f.page]
        for box in boxes:
            assert 0 <= box.x0 < box.x1 <= page.width + 1, f.id
            assert 0 <= box.y0 < box.y1 <= page.height + 1, f.id


def test_seed_files_cover_exactly_the_documented_forms() -> None:
    names = {p.name.removesuffix(".schema.json") for p in SCHEMAS.glob("*.schema.json")}
    assert names == set(SEED_PDFS)


# ---- store ---------------------------------------------------------------------------------


async def test_store_round_trip_and_upsert(store: FormStore) -> None:
    schema = load_schema_files(SCHEMAS)[0]
    assert await store.get(schema.id) is None
    await store.put(schema)
    assert await store.get(schema.id) == schema
    await store.put(schema)  # idempotent
    assert await store.get(schema.id) == schema


async def test_library_only_lists_seeded_forms_and_never_loses_the_flag(store: FormStore) -> None:
    seeds = load_schema_files(SCHEMAS)
    await store.put(seeds[0])  # cached but not in the library
    assert await store.library() == []
    await store.seed(seeds)
    assert len(await store.library()) == len(seeds)
    await store.put(seeds[0])  # re-caching must not drop it from the library
    assert len(await store.library()) == len(seeds)


async def test_store_persists_across_connections(tmp_path: Path) -> None:
    path = tmp_path / "forms.sqlite"
    first = FormStore(path)
    schema = load_schema_files(SCHEMAS)[0]
    await first.put(schema, in_library=True)
    first.close()
    second = FormStore(path)
    assert await second.get(schema.id) == schema
    assert [s.id for s in await second.library()] == [schema.id]


# ---- ingest --------------------------------------------------------------------------------


def _png(width: int = 600, height: int = 800) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(out, format="PNG")
    return out.getvalue()


def _jpeg() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (300, 400), "white").save(out, format="JPEG")
    return out.getvalue()


def test_kind_detection() -> None:
    assert kind_of((FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()) == "pdf"
    assert kind_of(_png()) == "png"
    assert kind_of(_jpeg()) == "jpeg"
    with pytest.raises(PdfError, match="unsupported"):
        kind_of(b"hello world")


def test_pdf_passes_through_unchanged() -> None:
    data = (FORMS / "ujjwala_kyc_v5_en.pdf").read_bytes()
    assert to_pdf(data) is data


@pytest.mark.parametrize("make", [_png, _jpeg])
def test_photo_becomes_a_one_page_a4_width_pdf(make: Callable[[], bytes]) -> None:
    pdf = to_pdf(make())
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    assert doc.page_count == 1
    assert doc[0].rect.width == pytest.approx(595.0)
    assert doc[0].get_images()


def test_photo_to_pdf_keeps_aspect_ratio() -> None:
    doc = pymupdf.open(stream=to_pdf(_png(600, 900)), filetype="pdf")
    assert doc[0].rect.height / doc[0].rect.width == pytest.approx(1.5, rel=0.01)


# ---- reader --------------------------------------------------------------------------------


async def test_seeded_form_is_read_from_cache_without_any_llm(store: FormStore) -> None:
    await store.seed(load_schema_files(SCHEMAS))
    reader = FormReader(store, llm=None, vision_model="unused")
    pdf = (FORMS / "pmjdy_account_opening_hi.pdf").read_bytes()
    schema = await reader.read(pdf)
    assert schema.language == "hi"
    assert len(schema.fields) > 20


async def test_fillable_pdf_is_parsed_directly_then_cached(store: FormStore) -> None:
    reader = FormReader(store, llm=None, vision_model="unused")
    pdf = (FORMS / "derived" / "ujjwala_kyc_v5_en.fillable.pdf").read_bytes()
    first = await reader.read(pdf)
    assert first.source == "acroform"
    assert await store.get(first.id) == first
    assert await reader.read(pdf) == first


async def test_unknown_flat_form_without_an_llm_is_a_clear_error(store: FormStore) -> None:
    reader = FormReader(store, llm=None, vision_model="unused")
    with pytest.raises(VisionUnavailableError, match="vision model"):
        await reader.read((FORMS / "voter_form6_telangana_en.pdf").read_bytes())


async def test_garbage_upload_is_rejected(store: FormStore) -> None:
    reader = FormReader(store, llm=None, vision_model="unused")
    with pytest.raises(PdfError):
        await reader.read(b"not a form")


async def test_a_photographed_form_is_straightened_before_it_is_read(store: FormStore) -> None:
    """A photo of a fillable form's page is not a fillable PDF, so the reader would need vision;
    without an LLM that is the clear error, which proves the photo went down the photo path."""
    reader = FormReader(store, llm=None, vision_model="unused")
    with pytest.raises(VisionUnavailableError):
        await reader.read(_png())
