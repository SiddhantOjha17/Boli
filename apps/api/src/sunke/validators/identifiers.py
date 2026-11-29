"""Aadhaar, PAN and IFSC validators."""

from __future__ import annotations

import re

from sunke.validators.digits import ascii_digits
from sunke.validators.result import Reason, ValidationResult

# --- Verhoeff checksum (used by Aadhaar) -----------------------------------------------------

_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)
_INV = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)


def verhoeff_is_valid(number: str) -> bool:
    """True if the digit string (check digit included) passes the Verhoeff checksum."""
    c = 0
    for i, ch in enumerate(reversed(number)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def verhoeff_check_digit(payload: str) -> str:
    """The check digit to append to `payload` (used to build valid numbers in tests)."""
    c = 0
    for i, ch in enumerate(reversed(payload)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


# --- Validators ------------------------------------------------------------------------------


def validate_aadhaar(raw: str) -> ValidationResult:
    """12 digits, first digit 2-9, Verhoeff checksum. Spaces and dashes are ignored."""
    cleaned = re.sub(r"[\s-]", "", ascii_digits(raw))
    if not cleaned:
        return ValidationResult.invalid(Reason.EMPTY)
    if not cleaned.isdigit():
        return ValidationResult.invalid(Reason.NOT_DIGITS)
    if len(cleaned) != 12:
        return ValidationResult.invalid(Reason.WRONG_LENGTH)
    if cleaned[0] in "01":
        return ValidationResult.invalid(Reason.BAD_START)
    if not verhoeff_is_valid(cleaned):
        return ValidationResult.invalid(Reason.BAD_CHECKSUM)
    return ValidationResult.valid(cleaned)


# 4th character of a PAN is the holder type.
PAN_HOLDER_TYPES = frozenset("ABCFGHLJPTK")
_PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")


def validate_pan(raw: str) -> ValidationResult:
    cleaned = re.sub(r"[\s-]", "", raw).upper()
    if not cleaned:
        return ValidationResult.invalid(Reason.EMPTY)
    if len(cleaned) != 10:
        return ValidationResult.invalid(Reason.WRONG_LENGTH)
    if not _PAN_RE.match(cleaned) or cleaned[3] not in PAN_HOLDER_TYPES:
        return ValidationResult.invalid(Reason.BAD_FORMAT)
    return ValidationResult.valid(cleaned)


_IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")


def validate_ifsc(raw: str) -> ValidationResult:
    cleaned = re.sub(r"[\s-]", "", raw).upper()
    if not cleaned:
        return ValidationResult.invalid(Reason.EMPTY)
    if len(cleaned) != 11:
        return ValidationResult.invalid(Reason.WRONG_LENGTH)
    if not _IFSC_RE.match(cleaned):
        return ValidationResult.invalid(Reason.BAD_FORMAT)
    return ValidationResult.valid(cleaned)
