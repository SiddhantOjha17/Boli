"""Mobile number, PIN code and email validators."""

from __future__ import annotations

import re

from sunke.validators.digits import ascii_digits
from sunke.validators.result import Reason, ValidationResult


def validate_mobile(raw: str) -> ValidationResult:
    """10-digit Indian mobile starting 6-9; a +91, 91 or leading 0 prefix is removed."""
    cleaned = re.sub(r"[\s()-]", "", ascii_digits(raw))
    if cleaned.startswith("+"):
        cleaned = cleaned[1:]
        if cleaned.startswith("91") and len(cleaned) == 12:
            cleaned = cleaned[2:]
    elif cleaned.startswith("91") and len(cleaned) == 12:
        cleaned = cleaned[2:]
    elif cleaned.startswith("0") and len(cleaned) == 11:
        cleaned = cleaned[1:]
    if not cleaned:
        return ValidationResult.invalid(Reason.EMPTY)
    if not cleaned.isdigit():
        return ValidationResult.invalid(Reason.NOT_DIGITS)
    if len(cleaned) != 10:
        return ValidationResult.invalid(Reason.WRONG_LENGTH)
    if cleaned[0] not in "6789":
        return ValidationResult.invalid(Reason.BAD_START)
    return ValidationResult.valid(cleaned)


def validate_pin(raw: str) -> ValidationResult:
    """6-digit PIN code; the first digit is never 0."""
    cleaned = re.sub(r"[\s-]", "", ascii_digits(raw))
    if not cleaned:
        return ValidationResult.invalid(Reason.EMPTY)
    if not cleaned.isdigit():
        return ValidationResult.invalid(Reason.NOT_DIGITS)
    if len(cleaned) != 6:
        return ValidationResult.invalid(Reason.WRONG_LENGTH)
    if cleaned[0] == "0":
        return ValidationResult.invalid(Reason.BAD_START)
    return ValidationResult.valid(cleaned)


# Pragmatic, not RFC-complete: one @, a dotted domain, no spaces. Real deliverability can only be
# confirmed by sending mail.
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")


def validate_email(raw: str) -> ValidationResult:
    cleaned = raw.strip().lower()
    if not cleaned:
        return ValidationResult.invalid(Reason.EMPTY)
    if not _EMAIL_RE.match(cleaned):
        return ValidationResult.invalid(Reason.BAD_FORMAT)
    return ValidationResult.valid(cleaned)
