import pytest

from sunke.validators.contact import validate_email
from sunke.validators.spoken_email import normalize_spoken_email


@pytest.mark.parametrize(
    ("spoken", "expected"),
    [
        ("ram dot kumar at the rate gmail dot com", "ram.kumar@gmail.com"),
        ("ram at gmail dot com", "ram@gmail.com"),
        ("ram underscore kumar at the rate of yahoo dot co dot in", "ram_kumar@yahoo.co.in"),
        ("ram dash kumar at outlook dot com", "ram-kumar@outlook.com"),
        ("राम डॉट कुमार एट द रेट जीमेल डॉट कॉम", "राम.कुमार@जीमेल.कॉम"),
        ("ram.kumar@gmail.com", "ram.kumar@gmail.com"),
        ("Ram.Kumar@Gmail.com", "ram.kumar@gmail.com"),
    ],
)
def test_spoken_symbols_become_an_address(spoken: str, expected: str) -> None:
    assert normalize_spoken_email(spoken) == expected


def test_result_feeds_the_validator() -> None:
    result = validate_email(normalize_spoken_email("ram dot kumar at the rate gmail dot com"))
    assert result.value == "ram.kumar@gmail.com"


def test_words_containing_at_are_not_mangled() -> None:
    assert normalize_spoken_email("data at example dot com") == "data@example.com"
