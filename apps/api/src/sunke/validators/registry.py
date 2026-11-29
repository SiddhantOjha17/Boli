"""One entry point: validate a value by field type."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from sunke.forms.field_types import FieldType
from sunke.validators.contact import validate_email, validate_mobile, validate_pin
from sunke.validators.dates import validate_date
from sunke.validators.identifiers import validate_aadhaar, validate_ifsc, validate_pan
from sunke.validators.numbers import validate_account_number, validate_number
from sunke.validators.result import Reason, ValidationResult


class Constraints(BaseModel):
    """Per-field limits that come from the form schema."""

    model_config = ConfigDict(frozen=True)

    minimum: Decimal | None = None
    maximum: Decimal | None = None
    not_future: bool = False  # for dates of birth
    max_length: int | None = None


def validate(
    field_type: FieldType,
    raw: str,
    *,
    today: date,
    constraints: Constraints | None = None,
) -> ValidationResult:
    """Validate `raw` as `field_type`. Types without a strict format only get emptiness and
    length checks."""
    rules = constraints or Constraints()
    match field_type:
        case FieldType.AADHAAR:
            return validate_aadhaar(raw)
        case FieldType.PAN:
            return validate_pan(raw)
        case FieldType.IFSC:
            return validate_ifsc(raw)
        case FieldType.MOBILE:
            return validate_mobile(raw)
        case FieldType.PIN:
            return validate_pin(raw)
        case FieldType.EMAIL:
            return validate_email(raw)
        case FieldType.ACCOUNT_NUMBER:
            return validate_account_number(raw)
        case FieldType.NUMBER:
            return validate_number(raw, minimum=rules.minimum, maximum=rules.maximum)
        case FieldType.DATE:
            return validate_date(raw, today=today, not_future=rules.not_future)
        case _:
            text = raw.strip()
            if not text:
                return ValidationResult.invalid(Reason.EMPTY)
            if rules.max_length is not None and len(text) > rules.max_length:
                return ValidationResult.invalid(Reason.WRONG_LENGTH)
            return ValidationResult.valid(text)
