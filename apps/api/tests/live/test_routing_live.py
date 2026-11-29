"""Real Claude routing a spoken need to a form in the library. Run with `make test-live`."""

from __future__ import annotations

import pytest

from sunke.adapters.llm.claude import ClaudeLLM
from sunke.config.languages import get_registry
from sunke.config.settings import REPO_ROOT, get_settings
from sunke.forms.pdfio import content_hash
from sunke.forms.routing import route_form
from sunke.forms.store import load_schema_files

FORMS = REPO_ROOT / "fixtures" / "forms"
LIBRARY = load_schema_files(FORMS / "schemas")


def form_id(pdf_name: str) -> str:
    return content_hash((FORMS / pdf_name).read_bytes())


PMJDY = form_id("pmjdy_account_opening_hi.pdf")
PMJDY_EN = form_id("pmjdy_account_opening_en.pdf")
UJJWALA = form_id("ujjwala_kyc_v5_en.pdf")
VOTER = form_id("voter_form6_telangana_en.pdf")
TAMIL_LOAN = form_id("tn_tabcedco_loan_application_ta.pdf")


@pytest.mark.live
@pytest.mark.parametrize(
    ("language", "utterance", "acceptable"),
    [
        ("hi", "मुझे गैस कनेक्शन चाहिए", {UJJWALA}),
        ("en", "I need a free LPG cylinder connection", {UJJWALA}),
        ("hi", "मेरा वोटर आईडी बनवाना है, मैं पहली बार वोट डालूंगा", {VOTER}),
        # the same form exists in Hindi and English: a Hindi speaker gets the Hindi one
        ("hi", "मुझे बैंक में खाता खुलवाना है", {PMJDY}),
        ("ta", "எனக்கு வங்கிக் கணக்கு தொடங்க வேண்டும்", {PMJDY, PMJDY_EN}),
        ("ta", "சுயதொழில் தொடங்க எனக்குக் கடன் வேண்டும்", {TAMIL_LOAN}),
    ],
)
async def test_clear_needs_pick_the_right_form(
    claude: ClaudeLLM, language: str, utterance: str, acceptable: set[str]
) -> None:
    decision = await route_form(
        claude, get_settings().claude_voice_model, utterance, get_registry().get(language), LIBRARY
    )
    assert decision.form_id in acceptable, decision
    assert decision.spoken_reply.strip()


@pytest.mark.live
async def test_farmer_asking_for_a_loan_is_never_sent_to_an_unrelated_form(
    claude: ClaudeLLM,
) -> None:
    """The demo line: 'Main kisaan hoon, mujhe loan chahiye.' A bank account comes first, so the
    Jan Dhan form is right; asking one clarifying question is also acceptable. A gas or voter
    form would be wrong."""
    decision = await route_form(
        claude,
        get_settings().claude_voice_model,
        "मैं किसान हूँ, मुझे लोन चाहिए",
        get_registry().get("hi"),
        LIBRARY,
    )
    assert decision.form_id in {PMJDY, PMJDY_EN, TAMIL_LOAN, None}, decision
    assert decision.spoken_reply.strip()


@pytest.mark.live
async def test_unrelated_request_picks_nothing_and_says_so(claude: ClaudeLLM) -> None:
    decision = await route_form(
        claude,
        get_settings().claude_voice_model,
        "मुझे पासपोर्ट बनवाना है",
        get_registry().get("hi"),
        LIBRARY,
    )
    assert decision.form_id is None
    assert decision.spoken_reply.strip()


@pytest.mark.live
async def test_vague_request_asks_a_question_instead_of_guessing(claude: ClaudeLLM) -> None:
    decision = await route_form(
        claude,
        get_settings().claude_voice_model,
        "मुझे सरकारी फॉर्म भरना है",
        get_registry().get("hi"),
        LIBRARY,
    )
    assert decision.form_id is None
    assert decision.needs_clarification
