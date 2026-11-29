from datetime import date
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sunke.forms.field_types import SENSITIVE_TYPES, FieldType, is_sensitive
from sunke.validators.contact import validate_email, validate_mobile, validate_pin
from sunke.validators.identifiers import (
    validate_aadhaar,
    validate_ifsc,
    validate_pan,
    verhoeff_check_digit,
    verhoeff_is_valid,
)
from sunke.validators.numbers import validate_account_number, validate_number
from sunke.validators.registry import Constraints, validate
from sunke.validators.result import Reason

TODAY = date(2026, 11, 29)


def make_aadhaar(payload11: str) -> str:
    return payload11 + verhoeff_check_digit(payload11)


# ---- Verhoeff / Aadhaar ---------------------------------------------------------------------


def test_verhoeff_published_test_vector() -> None:
    # Wikipedia's worked example: the check digit for 236 is 3.
    assert verhoeff_check_digit("236") == "3"
    assert verhoeff_is_valid("2363")
    assert not verhoeff_is_valid("2364")


aadhaar_payloads = st.from_regex(r"[2-9][0-9]{10}", fullmatch=True)


@given(aadhaar_payloads)
def test_any_correctly_checksummed_number_is_accepted(payload: str) -> None:
    number = make_aadhaar(payload)
    result = validate_aadhaar(number)
    assert result.ok
    assert result.value == number


@given(aadhaar_payloads, st.integers(0, 11), st.integers(1, 9))
def test_any_single_digit_error_is_caught(payload: str, position: int, shift: int) -> None:
    number = make_aadhaar(payload)
    wrong_digit = str((int(number[position]) + shift) % 10)
    corrupted = number[:position] + wrong_digit + number[position + 1 :]
    if corrupted[0] in "01":
        assert not validate_aadhaar(corrupted).ok
    else:
        assert validate_aadhaar(corrupted).reason is Reason.BAD_CHECKSUM


@given(aadhaar_payloads, st.integers(0, 10))
def test_adjacent_transpositions_are_caught(payload: str, position: int) -> None:
    number = make_aadhaar(payload)
    if number[position] == number[position + 1]:
        return  # swapping equal digits changes nothing
    swapped = list(number)
    swapped[position], swapped[position + 1] = swapped[position + 1], swapped[position]
    candidate = "".join(swapped)
    if candidate[0] in "01":
        return
    assert validate_aadhaar(candidate).reason is Reason.BAD_CHECKSUM


def test_aadhaar_formatting_is_ignored() -> None:
    number = make_aadhaar("23456789012")
    spaced = f"{number[:4]} {number[4:8]}-{number[8:]}"
    assert validate_aadhaar(spaced).value == number


def test_aadhaar_native_digits_are_accepted() -> None:
    number = make_aadhaar("23456789012")
    devanagari = number.translate(str.maketrans("0123456789", "०१२३४५६७८९"))
    assert validate_aadhaar(devanagari).value == number


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("", Reason.EMPTY),
        ("1234", Reason.WRONG_LENGTH),
        ("12345678901234", Reason.WRONG_LENGTH),
        ("23456789012a", Reason.NOT_DIGITS),
        ("123456789012", Reason.BAD_START),
        ("023456789012", Reason.BAD_START),
    ],
)
def test_aadhaar_rejections(raw: str, reason: Reason) -> None:
    assert validate_aadhaar(raw).reason is reason


# ---- PAN / IFSC -----------------------------------------------------------------------------


def test_pan_accepts_valid_and_normalizes_case() -> None:
    assert validate_pan("abcpe1234f").value == "ABCPE1234F"
    assert validate_pan("ABCPE 1234 F").ok


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("", Reason.EMPTY),
        ("ABCPE1234", Reason.WRONG_LENGTH),
        ("ABCZE1234F", Reason.BAD_FORMAT),  # 4th letter Z is not a holder type
        ("ABCPE12345", Reason.BAD_FORMAT),
        ("1BCPE1234F", Reason.BAD_FORMAT),
    ],
)
def test_pan_rejections(raw: str, reason: Reason) -> None:
    assert validate_pan(raw).reason is reason


def test_ifsc() -> None:
    assert validate_ifsc("sbin0001234").value == "SBIN0001234"
    assert validate_ifsc("SBIN1001234").reason is Reason.BAD_FORMAT  # 5th char must be 0
    assert validate_ifsc("SBIN000123").reason is Reason.WRONG_LENGTH
    assert validate_ifsc("").reason is Reason.EMPTY


# ---- mobile / PIN / email -------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    [
        "9876543210",
        "98765 43210",
        "+91 98765 43210",
        "919876543210",
        "09876543210",
        "+91-9876543210",
    ],
)
def test_mobile_accepts_common_formats(raw: str) -> None:
    assert validate_mobile(raw).value == "9876543210"


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("", Reason.EMPTY),
        ("98765", Reason.WRONG_LENGTH),
        ("5876543210", Reason.BAD_START),
        ("98765abcde", Reason.NOT_DIGITS),
    ],
)
def test_mobile_rejections(raw: str, reason: Reason) -> None:
    assert validate_mobile(raw).reason is reason


def test_pin() -> None:
    assert validate_pin("110 001").value == "110001"
    assert validate_pin("011001").reason is Reason.BAD_START
    assert validate_pin("1100").reason is Reason.WRONG_LENGTH
    assert validate_pin("").reason is Reason.EMPTY


def test_email() -> None:
    assert validate_email(" Ram.Kumar@Example.COM ").value == "ram.kumar@example.com"
    for bad in ("ram.kumar", "ram@", "@example.com", "ram kumar@example.com", "ram@example"):
        assert validate_email(bad).reason is Reason.BAD_FORMAT, bad


# ---- numbers --------------------------------------------------------------------------------


def test_number_ignores_indian_grouping_and_currency() -> None:
    assert validate_number("₹ 1,50,000").value == "150000"
    assert validate_number("Rs. 2,500.50").value == "2500.5"


def test_number_limits() -> None:
    assert validate_number("5", minimum=Decimal(10)).reason is Reason.BELOW_MIN
    assert validate_number("50", maximum=Decimal(10)).reason is Reason.ABOVE_MAX
    assert validate_number("abc").reason is Reason.NOT_A_NUMBER
    assert validate_number("nan").reason is Reason.NOT_A_NUMBER
    assert validate_number("").reason is Reason.EMPTY


def test_account_number_length_bounds() -> None:
    assert validate_account_number("1234 5678 9012").value == "123456789012"
    assert validate_account_number("12345678").reason is Reason.WRONG_LENGTH
    assert validate_account_number("1" * 19).reason is Reason.WRONG_LENGTH


# ---- registry -------------------------------------------------------------------------------


def test_registry_dispatches_by_type() -> None:
    assert validate(FieldType.PIN, "110001", today=TODAY).ok
    assert validate(FieldType.AADHAAR, "123", today=TODAY).reason is Reason.WRONG_LENGTH
    assert (
        validate(
            FieldType.NUMBER, "5", today=TODAY, constraints=Constraints(maximum=Decimal(3))
        ).reason
        is Reason.ABOVE_MAX
    )


def test_free_text_types_only_check_presence_and_length() -> None:
    assert validate(FieldType.NAME, "  Ram Kumar ", today=TODAY).value == "Ram Kumar"
    assert validate(FieldType.NAME, "   ", today=TODAY).reason is Reason.EMPTY
    too_long = validate(
        FieldType.TEXT, "abcdef", today=TODAY, constraints=Constraints(max_length=3)
    )
    assert too_long.reason is Reason.WRONG_LENGTH


def test_every_field_type_can_be_validated() -> None:
    for field_type in FieldType:
        assert validate(field_type, "", today=TODAY).reason is Reason.EMPTY, field_type


def test_sensitive_types() -> None:
    assert is_sensitive(FieldType.AADHAAR)
    assert not is_sensitive(FieldType.NAME)
    assert FieldType.PAN in SENSITIVE_TYPES
