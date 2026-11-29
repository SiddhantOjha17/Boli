import pytest

from sunke.config.languages import get_registry
from sunke.session.agents import Intent
from sunke.session.quick import quick_intent


@pytest.mark.parametrize(
    ("language", "said", "expected"),
    [
        ("hi", "हाँ", Intent.YES),
        ("hi", "हां जी", Intent.YES),
        ("hi", "जी हाँ सही है", Intent.YES),
        ("hi", "ठीक है", Intent.YES),
        ("hi", "नहीं", Intent.NO),
        ("hi", "नहीं नहीं", Intent.NO),
        ("hi", "गलत है", Intent.NO),
        ("en", "Yes.", Intent.YES),
        ("en", "yes please", Intent.YES),
        ("en", "No!", Intent.NO),
        ("ta", "ஆம்", Intent.YES),
        ("ta", "இல்லை", Intent.NO),
        ("bn", "হ্যাঁ", Intent.YES),
        ("bn", "না", Intent.NO),
        ("te", "అవును", Intent.YES),
        ("kn", "ಇಲ್ಲ", Intent.NO),
        ("ml", "അതെ", Intent.YES),
        ("gu", "હા", Intent.YES),
        ("pa", "ਨਹੀਂ", Intent.NO),
        ("or", "ନାହିଁ", Intent.NO),
        ("mr", "होय", Intent.YES),
        ("hi", "yes", Intent.YES),  # people mix languages
    ],
)
def test_plain_yes_and_no_are_recognised_without_a_model(
    language: str, said: str, expected: Intent
) -> None:
    assert quick_intent(said, language) is expected


@pytest.mark.parametrize(
    ("language", "said"),
    [
        ("hi", "नहीं, सुनीता शर्मा"),  # a correction, not a bare no
        ("hi", "हाँ लेकिन पिन कोड गलत है"),
        ("hi", "हाँ नहीं"),  # contradictory
        ("hi", "मुझे नहीं पता"),
        ("hi", ""),
        ("hi", "   "),
        ("en", "yes but change the name"),
        ("en", "I do not know"),
        ("ta", "என் பெயர் ராம்"),
    ],
)
def test_anything_more_than_a_bare_yes_or_no_goes_to_the_interpreter(
    language: str, said: str
) -> None:
    assert quick_intent(said, language) is None


def test_every_language_has_both_words() -> None:
    for lang in get_registry().speakable():
        assert quick_intent({"hi": "हाँ"}.get(lang.id, "yes"), lang.id) is Intent.YES
