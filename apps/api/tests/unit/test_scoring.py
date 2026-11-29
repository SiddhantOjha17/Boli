import pytest
from hypothesis import given
from hypothesis import strategies as st

from sunke.evaluation.scoring import (
    char_error_rate,
    date_matches,
    digits_in_order,
    edit_distance,
    normalize_text,
    score_text,
)
from sunke.validators.digits import ascii_digits


@given(st.text(max_size=40))
def test_edit_distance_to_self_is_zero(text: str) -> None:
    assert edit_distance(text, text) == 0


@given(st.text(max_size=30), st.text(max_size=30))
def test_edit_distance_is_symmetric_and_bounded(a: str, b: str) -> None:
    assert edit_distance(a, b) == edit_distance(b, a)
    assert edit_distance(a, b) <= max(len(a), len(b))


def test_edit_distance_known_values() -> None:
    assert edit_distance("kitten", "sitting") == 3
    assert edit_distance("", "abc") == 3


def test_normalize_ignores_case_punctuation_and_spacing() -> None:
    assert normalize_text("  Ram,   Kumar! ") == "ram kumar"


def test_normalize_treats_composed_and_decomposed_unicode_alike() -> None:
    assert normalize_text("क़") == normalize_text("क़")


def test_cer_is_zero_for_equivalent_text() -> None:
    assert char_error_rate("राम कुमार", "राम कुमार।") == 0.0


def test_cer_ignores_spacing_differences() -> None:
    assert char_error_rate("राम कुमार", "रामकुमार।") == 0.0
    assert char_error_rate("Ram Kumar", "Ramkumar.") == 0.0


def test_cer_counts_errors() -> None:
    assert char_error_rate("abcd", "abxd") == pytest.approx(0.25)


def test_score_text_is_clipped_to_unit_interval() -> None:
    assert score_text("ab", "completely different and much longer") == 0.0
    assert score_text("same", "same") == 1.0


def test_native_digits_are_converted() -> None:
    assert ascii_digits("९८७६५४३२१०") == "9876543210"  # Devanagari
    assert ascii_digits("৯৮৭৬") == "9876"  # Bengali
    assert ascii_digits("௯௮௭") == "987"  # Tamil


def test_digits_in_order_ignores_separators_and_glyphs() -> None:
    assert digits_in_order("9876543210", "मेरा नंबर 98765 43210 है")
    assert digits_in_order("9876543210", "९८७६५४३२१०")
    assert not digits_in_order("9876543210", "9876543211")
    assert not digits_in_order("9876543210", "nine eight seven")


def test_date_matches_requires_every_group_as_a_whole_number() -> None:
    assert date_matches(["15", "1980"], "15 मार्च 1980")
    assert not date_matches(["15", "1980"], "15 मार्च 19800")
    assert not date_matches(["15", "1980"], "मार्च 1980")
