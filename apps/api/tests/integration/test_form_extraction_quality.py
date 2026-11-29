"""Quality of the stored extractions (the real Claude output that seeds the library) against
hand-labeled ground truth. Deterministic: it scores files, it does not call the API."""

from __future__ import annotations

import pytest

from sunke.config.settings import REPO_ROOT
from sunke.evaluation.forms import EXPECTED_DIR, load_expected, score_form
from sunke.forms.schema import FormSchema

FORMS = REPO_ROOT / "fixtures" / "forms"

# Thresholds were set after the first measured run (see docs/STATUS.md) and sit just under it, so
# a regression in the extractor, prompt, or geometry code fails here.
THRESHOLDS = {
    "pmjdy_account_opening_hi": {"position": 0.75, "type": 0.70},
    "ujjwala_kyc_v5_en": {"position": 0.75, "type": 0.70},
}


def load(name: str) -> FormSchema:
    return FormSchema.model_validate_json(
        (FORMS / "schemas" / f"{name}.schema.json").read_text("utf-8")
    )


@pytest.mark.parametrize("name", THRESHOLDS)
def test_extraction_meets_the_quality_bar(name: str) -> None:
    expected = load_expected(EXPECTED_DIR / f"{name}.expected.yaml")
    score = score_form(load(name), expected)
    report = (
        f"{name}: position {score.position_recall:.2f}, type {score.type_accuracy:.2f}, "
        f"label {score.mean_label_similarity:.2f} over {score.total} fields\n"
        + "\n".join(score.misses())
    )
    print(report)
    assert score.position_recall >= THRESHOLDS[name]["position"], report
    assert score.type_accuracy >= THRESHOLDS[name]["type"], report


def test_expected_files_name_forms_that_exist() -> None:
    for path in EXPECTED_DIR.glob("*.expected.yaml"):
        assert (FORMS / load_expected(path).form).exists(), path.name


@pytest.mark.parametrize("name", THRESHOLDS)
def test_no_answer_area_is_absurdly_large(name: str) -> None:
    """Point-in-box recall cannot see a box that swallowed half the page, so check size too."""
    schema = load(name)
    for f in schema.fillable_fields():
        page = schema.pages[f.page]
        for box in ([f.bbox] if f.bbox else []) + [o.bbox for o in f.options if o.bbox]:
            assert box.area <= 0.2 * page.width * page.height, (f.id, f.label, box)
