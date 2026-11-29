import pytest

from sunke.validators.dates import parse_spoken_date
from sunke.validators.english_numbers import words_to_digits


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ("fifteenth of March nineteen eighty", "15 of March 1980"),
        ("fifteen March nineteen eighty five", "15 March 1985"),
        ("twenty second of July two thousand five", "22 of July 2005"),
        ("march first twenty twenty", "march 1 2020"),
        ("the thirty first of december nineteen ninety nine", "the 31 of december 1999"),
        ("two thousand", "2000"),
        ("five", "5"),
        ("no numbers here", "no numbers here"),
        ("15 March 1980", "15 March 1980"),
    ],
)
def test_number_words_become_digits(said: str, expected: str) -> None:
    assert words_to_digits(said) == expected


@pytest.mark.parametrize(
    ("said", "iso"),
    [
        ("fifteenth of March 1980", "1980-03-15"),
        ("fifteenth of March nineteen eighty", "1980-03-15"),
        ("second of January two thousand five", "2005-01-02"),
        ("thirty first december nineteen ninety nine", "1999-12-31"),
        ("15 मार्च 1980", "1980-03-15"),
    ],
)
def test_dates_said_in_words_parse(said: str, iso: str) -> None:
    assert parse_spoken_date(said).iso() == iso


def test_incomplete_word_dates_still_report_what_is_missing() -> None:
    assert parse_spoken_date("fifteenth of March").missing == ("year",)
