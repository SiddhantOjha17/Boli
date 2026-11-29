from datetime import date

import pytest

from sunke.validators.consistency import age_matches_dob, age_on, names_match, pin_matches_state


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Ram Kumar", "ram  kumar"),
        ("Shri Ram Kumar", "Ram Kumar"),
        ("Kumar Ram", "Ram Kumar"),
        ("R Kumar", "Ram Kumar"),
        ("Ram Kumar", "Ramkumar"),
        ("श्री राम कुमार", "राम कुमार"),
        ("राम कुमार", "कुमार राम"),
    ],
)
def test_same_name_written_differently_matches(a: str, b: str) -> None:
    assert names_match(a, b)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Ram Kumar", "Shyam Kumar"),
        ("Ram Kumar", "Ram"),
        ("Ram Kumar", ""),
        ("राम कुमार", "श्याम कुमार"),
        ("S Kumar", "Ram Kumar"),
    ],
)
def test_different_names_do_not_match(a: str, b: str) -> None:
    assert not names_match(a, b)


def test_age_on_birthday_boundaries() -> None:
    born = date(1980, 3, 15)
    assert age_on(born, date(2026, 3, 14)) == 45
    assert age_on(born, date(2026, 3, 15)) == 46
    assert age_on(born, date(2026, 11, 29)) == 46


def test_leap_day_birthdays() -> None:
    born = date(2000, 2, 29)
    assert age_on(born, date(2026, 2, 28)) == 25
    assert age_on(born, date(2026, 3, 1)) == 26


def test_age_matches_dob() -> None:
    assert age_matches_dob(46, date(1980, 3, 15), date(2026, 11, 29))
    assert not age_matches_dob(40, date(1980, 3, 15), date(2026, 11, 29))


def test_pin_zone_matches_state() -> None:
    assert pin_matches_state("110001", "Delhi") is True
    assert pin_matches_state("600001", "Tamil Nadu") is True
    assert pin_matches_state("600001", "tamil nadu") is True
    assert pin_matches_state("600001", "Maharashtra") is False
    assert pin_matches_state("751001", "Orissa") is True
    assert pin_matches_state("400001", "Jammu & Kashmir") is False


def test_unknown_state_or_malformed_pin_stays_silent() -> None:
    assert pin_matches_state("110001", "Atlantis") is None
    assert pin_matches_state("11", "Delhi") is None
    assert pin_matches_state("910001", "Delhi") is None  # zone 9 is army post offices
