"""Result type shared by all validators."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class Reason(StrEnum):
    """Why a value was rejected. The agent turns these into a spoken sentence in the user's
    language at runtime; validators never produce user-facing text."""

    EMPTY = "empty"
    WRONG_LENGTH = "wrong_length"
    NOT_DIGITS = "not_digits"
    BAD_START = "bad_start"  # e.g. Aadhaar starting with 0 or 1, mobile not starting 6-9
    BAD_CHECKSUM = "bad_checksum"
    BAD_FORMAT = "bad_format"
    NOT_A_DATE = "not_a_date"
    IMPOSSIBLE_DATE = "impossible_date"
    FUTURE_DATE = "future_date"
    TOO_OLD = "too_old"
    NOT_A_NUMBER = "not_a_number"
    BELOW_MIN = "below_min"
    ABOVE_MAX = "above_max"


class ValidationResult(BaseModel):
    """`value` is the cleaned, canonical form (digits only, upper-case, ISO date...) when valid."""

    model_config = ConfigDict(frozen=True)

    ok: bool
    value: str | None = None
    reason: Reason | None = None

    @classmethod
    def valid(cls, value: str) -> ValidationResult:
        return cls(ok=True, value=value)

    @classmethod
    def invalid(cls, reason: Reason) -> ValidationResult:
        return cls(ok=False, reason=reason)
