"""Reading a spoken answer for types that must never go through a language model.

Numbers, dates, codes and emails are parsed and validated by code. The person's words are not
sent anywhere for these; a model only ever sees the *absence* of such an answer (for example "I do
not have it").
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sunke.forms.field_types import FieldType
from sunke.forms.schema import FormField
from sunke.validators.dates import parse_spoken_date
from sunke.validators.digits import ascii_digits, group_digits, parse_spoken_digits
from sunke.validators.registry import Constraints, validate
from sunke.validators.result import Reason
from sunke.validators.spoken_email import normalize_spoken_email

CODE_TYPES = frozenset(
    {
        FieldType.AADHAAR,
        FieldType.MOBILE,
        FieldType.ACCOUNT_NUMBER,
        FieldType.PIN,
        FieldType.NUMBER,
        FieldType.DATE,
        FieldType.PAN,
        FieldType.IFSC,
        FieldType.EMAIL,
    }
)
_DIGITS_TYPES = frozenset(
    {FieldType.AADHAAR, FieldType.MOBILE, FieldType.ACCOUNT_NUMBER, FieldType.PIN}
)


@dataclass(frozen=True)
class Captured:
    ok: bool
    value: str | None = None  # canonical value when ok
    reason: Reason | None = None  # why not, when not ok


def is_code_field(field: FormField) -> bool:
    return field.type in CODE_TYPES


def capture(
    field: FormField,
    utterance: str,
    language_id: str,
    *,
    today: date,
    is_birth_date: bool = False,
) -> Captured | None:
    """Parse `utterance` as the answer to a code-like field.

    Returns None if the utterance does not look like an attempt at an answer at all (no digits,
    no date, no address), so the caller can treat it as a command or question instead.
    """
    kind = field.type

    if kind in _DIGITS_TYPES:
        digits = parse_spoken_digits(utterance, language_id).digits
        if not digits:
            return None
        return _checked(validate(kind, digits, today=today))

    if kind is FieldType.NUMBER:
        plain = validate(kind, utterance, today=today, constraints=Constraints())
        if plain.ok:
            return Captured(True, plain.value)
        digits = parse_spoken_digits(utterance, language_id).digits
        if not digits:
            return None
        return _checked(validate(kind, digits, today=today))

    if kind is FieldType.DATE:
        parsed = parse_spoken_date(utterance)
        if parsed.day is None and parsed.month is None and parsed.year is None:
            return None
        iso = parsed.iso()
        if iso is None:
            reason = Reason.NOT_A_DATE if not parsed.complete else Reason.IMPOSSIBLE_DATE
            return Captured(False, reason=reason)
        return _checked(
            validate(kind, iso, today=today, constraints=Constraints(not_future=is_birth_date))
        )

    if kind in (FieldType.PAN, FieldType.IFSC):
        compact = "".join(ch for ch in ascii_digits(utterance) if ch.isascii() and ch.isalnum())
        if len(compact) < 4:
            return None
        return _checked(validate(kind, compact, today=today))

    if kind is FieldType.EMAIL:
        email = normalize_spoken_email(utterance)
        if "@" not in email:
            return None
        return _checked(validate(kind, email, today=today))

    return None


def _checked(result: object) -> Captured:
    from sunke.validators.result import ValidationResult

    assert isinstance(result, ValidationResult)
    return Captured(result.ok, result.value, result.reason)


def speakable(field: FormField, value: str) -> str:
    """How to say a captured value aloud when confirming it: digits in groups of four."""
    if field.type in (
        FieldType.AADHAAR,
        FieldType.ACCOUNT_NUMBER,
        FieldType.MOBILE,
        FieldType.PIN,
    ):
        return group_digits(value, 4)
    if field.type is FieldType.DATE:
        try:
            d = date.fromisoformat(value)
        except ValueError:
            return value
        return f"{d.day}/{d.month}/{d.year}"
    if field.type in (FieldType.PAN, FieldType.IFSC):
        return " ".join(value)
    return value
