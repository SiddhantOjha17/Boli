"""Plain numbers and account numbers."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from sunke.validators.digits import ascii_digits
from sunke.validators.result import Reason, ValidationResult


def validate_number(
    raw: str, *, minimum: Decimal | None = None, maximum: Decimal | None = None
) -> ValidationResult:
    """A decimal number; commas (including Indian lakh grouping) and rupee signs are ignored."""
    cleaned = re.sub(r"[,\s₹]|rs\.?", "", ascii_digits(raw.lower()))
    if not cleaned:
        return ValidationResult.invalid(Reason.EMPTY)
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return ValidationResult.invalid(Reason.NOT_A_NUMBER)
    if not value.is_finite():
        return ValidationResult.invalid(Reason.NOT_A_NUMBER)
    if minimum is not None and value < minimum:
        return ValidationResult.invalid(Reason.BELOW_MIN)
    if maximum is not None and value > maximum:
        return ValidationResult.invalid(Reason.ABOVE_MAX)
    return ValidationResult.valid(format(value.normalize(), "f"))


def validate_account_number(raw: str) -> ValidationResult:
    """Bank account numbers are 9 to 18 digits across Indian banks."""
    cleaned = re.sub(r"[\s-]", "", ascii_digits(raw))
    if not cleaned:
        return ValidationResult.invalid(Reason.EMPTY)
    if not cleaned.isdigit():
        return ValidationResult.invalid(Reason.NOT_DIGITS)
    if not 9 <= len(cleaned) <= 18:
        return ValidationResult.invalid(Reason.WRONG_LENGTH)
    return ValidationResult.valid(cleaned)
