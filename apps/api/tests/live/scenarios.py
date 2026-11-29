"""Helpers for scenario tests: short forms cut from the real ones, and a person who answers."""

from __future__ import annotations

import asyncio
from pathlib import Path

from sunke.config.settings import REPO_ROOT
from sunke.forms.pdfio import content_hash
from sunke.forms.schema import FormField
from sunke.session import flow
from sunke.session.engine import ConversationEngine, Reply, Services
from sunke.session.state import Phase, Session
from sunke.validators.identifiers import verhoeff_check_digit

FORMS = REPO_ROOT / "fixtures" / "forms"
HINDI_PDF = FORMS / "pmjdy_account_opening_hi.pdf"
UJJWALA_PDF = FORMS / "ujjwala_kyc_v5_en.pdf"
TAMIL_PDF = FORMS / "tn_tabcedco_loan_application_ta.pdf"

AADHAAR = "23456789012" + verhoeff_check_digit("23456789012")
MOBILE = "9876543210"


def spaced(digits: str) -> str:
    return " ".join(digits[i : i + 4] for i in range(0, len(digits), 4))


async def mini_form(services: Services, pdf_path: object, label_starts: list[str]) -> str:
    """Cut a short form (only the named fields, in that order) out of a real form's schema and
    return its id. The PDF and page geometry are the real ones."""
    pdf = await asyncio.to_thread(Path(str(pdf_path)).read_bytes)
    form_id = content_hash(pdf)
    full = await services.forms.get(form_id)
    assert full is not None
    chosen: list[FormField] = []
    for start in label_starts:
        match = next(f for f in full.fields if f.label.startswith(start) and f not in chosen)
        chosen.append(match)
    await services.forms.put(full.model_copy(update={"fields": tuple(chosen)}))
    return form_id


async def begin(
    engine: ConversationEngine, services: Services, language: str, form_id: str
) -> tuple[Session, Reply]:
    session, _ = await engine.start(language)
    reply = await engine.choose_form(session.id, form_id)
    return session, reply


def current(services: Services, session_id: str) -> FormField | None:
    return flow.current_field(services.store.get(session_id))


async def phrases(services: Services, language: str):
    return await services.agents.phrases(services.registry.get(language))


def phase_of(services: Services, session_id: str) -> Phase:
    return services.store.get(session_id).phase
