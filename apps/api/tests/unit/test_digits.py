import pytest
from hypothesis import given
from hypothesis import strategies as st

from sunke.config.languages import get_registry
from sunke.evaluation.answers import load_answers
from sunke.validators.digits import ascii_digits, group_digits, parse_spoken_digits


def test_parses_digits_in_any_script_and_grouping() -> None:
    assert parse_spoken_digits("98765 43210", "hi").digits == "9876543210"
    assert parse_spoken_digits("९८७६५४३२१०", "hi").digits == "9876543210"
    assert parse_spoken_digits("मेरा नंबर 9876543210 है", "hi").digits == "9876543210"


@pytest.mark.parametrize("language_id", [lang.id for lang in get_registry().languages])
def test_the_spoken_digit_answer_for_every_language_parses(language_id: str) -> None:
    """The fixture answer is the digits 9876543210 spoken as words in that language."""
    said = load_answers().text_for(language_id, "number")
    parsed = parse_spoken_digits(said, language_id)
    assert parsed.digits == "9876543210", parsed
    assert parsed.unrecognized == ()


def test_english_words_work_inside_other_languages() -> None:
    assert parse_spoken_digits("नौ आठ seven six", "hi").digits == "9876"


def test_double_and_triple() -> None:
    assert parse_spoken_digits("double nine eight", "en").digits == "998"
    assert parse_spoken_digits("triple one", "en").digits == "111"
    assert parse_spoken_digits("डबल नौ आठ", "hi").digits == "998"


def test_unknown_words_are_reported_not_guessed() -> None:
    parsed = parse_spoken_digits("my number is nine eight", "en")
    assert parsed.digits == "98"
    assert parsed.unrecognized == ("my", "number", "is")


def test_empty_input() -> None:
    assert parse_spoken_digits("", "en").digits == ""


@given(st.text(alphabet="0123456789", min_size=1, max_size=20))
def test_group_digits_round_trips(digits: str) -> None:
    assert group_digits(digits).replace(" ", "") == digits


def test_group_digits_in_fours() -> None:
    assert group_digits("987654321012") == "9876 5432 1012"
    assert group_digits("12345") == "1234 5"


def test_group_digits_rejects_bad_size() -> None:
    with pytest.raises(ValueError, match="positive"):
        group_digits("123", 0)


def test_native_digit_conversion() -> None:
    assert ascii_digits("९८৭௬") == "9876"
