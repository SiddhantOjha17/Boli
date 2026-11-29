from datetime import date

import pytest

from sunke.validators.dates import parse_spoken_date, validate_date
from sunke.validators.result import Reason

TODAY = date(2026, 11, 29)

# Real transcripts returned by Sarvam saaras:v4 for "15 March 1980" in each language
# (captured in the live language matrix on 2026-11-29).
REAL_STT_TRANSCRIPTS = {
    "hi": "15 मार्च 1980।",
    "en": "15th March 1980.",
    "ta": "15 மார்ச் 1980.",
    "bn": "15 মার্চ 1980।",
    "mr": "15 मार्च 1980.",
    "te": "15 మార్చి 1980.",
    "kn": "15 ಮಾರ್ಚ್ 1980.",
    "ml": "15 മാർച്ച് 1980.",
    "gu": "15 માર્ચ 1980.",
    "pa": "15 ਮਾਰਚ 1980।",
    "or": "15 ମାର୍ଚ୍ଚ 1986।",  # the STT heard 1986; the month and day must still parse
}


@pytest.mark.parametrize(("language", "transcript"), REAL_STT_TRANSCRIPTS.items())
def test_real_stt_transcripts_parse(language: str, transcript: str) -> None:
    parsed = parse_spoken_date(transcript)
    assert (parsed.day, parsed.month) == (15, 3), language
    assert parsed.year == (1986 if language == "or" else 1980)


@pytest.mark.parametrize(
    "text",
    ["15/03/1980", "15-3-1980", "15.03.1980", "15 / 03 / 1980", "१५/०३/१९८०", "15 mar 1980"],
)
def test_numeric_and_abbreviated_forms(text: str) -> None:
    assert parse_spoken_date(text).iso() == "1980-03-15"


def test_numeric_dates_are_day_first() -> None:
    assert parse_spoken_date("05/03/1980").iso() == "1980-03-05"


def test_missing_parts_are_reported_so_the_agent_can_ask() -> None:
    assert parse_spoken_date("March 1980").missing == ("day",)
    assert parse_spoken_date("15 March").missing == ("year",)
    assert parse_spoken_date("fifteenth of the third month").missing == ("day", "month", "year")


def test_two_digit_year_is_not_guessed() -> None:
    assert "year" in parse_spoken_date("15 March 80").missing


def test_validate_accepts_iso_and_spoken() -> None:
    assert validate_date("1980-03-15", today=TODAY).value == "1980-03-15"
    assert validate_date("15 मार्च 1980।", today=TODAY).value == "1980-03-15"


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("", Reason.EMPTY),
        ("hello", Reason.NOT_A_DATE),
        ("31/02/1980", Reason.IMPOSSIBLE_DATE),
        ("29/02/1981", Reason.IMPOSSIBLE_DATE),
        ("15/03/1850", Reason.TOO_OLD),
    ],
)
def test_validate_rejections(raw: str, reason: Reason) -> None:
    assert validate_date(raw, today=TODAY).reason is reason


def test_leap_day_is_valid_in_a_leap_year() -> None:
    assert validate_date("29/02/1980", today=TODAY).value == "1980-02-29"


def test_future_dates_only_rejected_when_requested() -> None:
    assert validate_date("1/1/2030", today=TODAY).ok
    assert validate_date("1/1/2030", today=TODAY, not_future=True).reason is Reason.FUTURE_DATE
    assert validate_date("29/11/2026", today=TODAY, not_future=True).ok  # today is allowed
