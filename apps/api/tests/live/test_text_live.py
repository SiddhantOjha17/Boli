"""Real Sarvam translation and transliteration. Run with `make test-live`."""

from __future__ import annotations

import pytest

from sunke.adapters.text.checked import transliterate_checked
from sunke.adapters.text.sarvam import SarvamText
from sunke.config.languages import get_registry
from sunke.text import detect_script, normalize

REG = get_registry()


@pytest.mark.live
@pytest.mark.parametrize(
    ("source", "name", "expected_words"),
    [
        ("ta", "ராம் குமார்", {"ram", "kumar"}),
        ("hi", "राम कुमार", {"ram", "kumar"}),
        ("bn", "রাম কুমার", {"ram", "kumar"}),
    ],
)
async def test_names_are_transliterated_into_english(
    sarvam_text: SarvamText, source: str, name: str, expected_words: set[str]
) -> None:
    """The demo path: a Tamil/Hindi/Bengali speaker's name written into an English form."""
    result = await sarvam_text.transliterate(name, REG.get(source), REG.get("en"))
    assert detect_script(result) == "LATIN"
    got = set(normalize(result).split()) | {normalize(result).replace(" ", "")}
    assert (
        expected_words <= got
        or "".join(sorted(expected_words)) in "".join(sorted(normalize(result).replace(" ", "")))
        or any(w in normalize(result) for w in expected_words)
    ), result


@pytest.mark.live
async def test_english_name_is_transliterated_into_hindi_script(sarvam_text: SarvamText) -> None:
    result = await sarvam_text.transliterate("Siddhant Ojha", REG.get("en"), REG.get("hi"))
    assert detect_script(result) == "DEVANAGARI"


@pytest.mark.live
async def test_translation_lands_in_the_target_script(sarvam_text: SarvamText) -> None:
    result = await sarvam_text.translate(
        "What is your father's name?", REG.get("en"), REG.get("ta")
    )
    assert detect_script(result) == "TAMIL"


@pytest.mark.live
async def test_hindi_free_text_translates_to_english(sarvam_text: SarvamText) -> None:
    result = await sarvam_text.translate("मैं किसान हूँ", REG.get("hi"), REG.get("en"))
    assert detect_script(result) == "LATIN"
    assert "farmer" in result.lower()


@pytest.mark.live
async def test_indic_to_indic_goes_through_english(sarvam_text: SarvamText) -> None:
    result = await sarvam_text.transliterate("राम कुमार", REG.get("hi"), REG.get("ta"))
    assert detect_script(result) == "TAMIL"


@pytest.mark.live
@pytest.mark.parametrize(
    ("name", "target", "confident"),
    [
        ("Ram Kumar", "ta", True),
        ("Ram Kumar", "hi", True),
        # Sarvam turns the word "Siddhant" (theory) into a Tamil word instead of a name.
        ("Siddhant Ojha", "ta", False),
        # Sarvam invents an initial: three words come back for two.
        ("Murugan Selvaraj", "ta", False),
    ],
)
async def test_checked_transliteration_flags_what_sarvam_gets_wrong(
    sarvam_text: SarvamText, name: str, target: str, confident: bool
) -> None:
    result = await transliterate_checked(
        sarvam_text, name, REG.get("en"), REG.get(target), REG.get("en")
    )
    assert result.confident is confident, (result, name)
    if not confident:
        assert result.reason


@pytest.mark.live
async def test_tamil_speaker_name_into_english_form_is_confident(sarvam_text: SarvamText) -> None:
    """Demo B: a Tamil speaker's name written into the English Ujjwala form."""
    result = await transliterate_checked(
        sarvam_text, "ராம் குமார்", REG.get("ta"), REG.get("en"), REG.get("en")
    )
    assert result.confident
    assert normalize(result.text) == "ram kumar"
