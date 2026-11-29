"""Real Claude vision reading a real form from scratch. Run with `make test-live` (slow, costs
money: one page of the Hindi Jan Dhan scan)."""

from __future__ import annotations

import pytest

from sunke.adapters.llm.claude import ClaudeLLM
from sunke.config.settings import REPO_ROOT, get_settings
from sunke.evaluation.forms import EXPECTED_DIR, load_expected, score_form
from sunke.forms.reader import FormReader
from sunke.forms.store import FormStore

FORMS = REPO_ROOT / "fixtures" / "forms"


@pytest.mark.live
async def test_hindi_scan_is_read_from_scratch_and_meets_the_bar(claude: ClaudeLLM) -> None:
    store = FormStore()  # empty: nothing cached, so this really calls Claude
    reader = FormReader(store, claude, get_settings().claude_vision_model)
    schema = await reader.read((FORMS / "pmjdy_account_opening_hi.pdf").read_bytes())

    assert schema.source == "vision"
    assert schema.language == "hi"
    expected = load_expected(EXPECTED_DIR / "pmjdy_account_opening_hi.expected.yaml")
    score = score_form(schema, expected)
    report = (
        f"position {score.position_recall:.2f}, type {score.type_accuracy:.2f}, "
        f"label {score.mean_label_similarity:.2f}\n" + "\n".join(score.misses())
    )
    # Model output varies run to run, so the live bar is a little below the stored-run bar.
    assert score.position_recall >= 0.7, report
    assert score.type_accuracy >= 0.65, report

    # Second read of the same file comes from the cache: no further model call is needed.
    again = await FormReader(store, None, "unused").read(
        (FORMS / "pmjdy_account_opening_hi.pdf").read_bytes()
    )
    assert again == schema
