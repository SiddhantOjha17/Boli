"""Semantic types a form field can have. Drives validation and how an answer is collected."""

from __future__ import annotations

from enum import StrEnum


class FieldType(StrEnum):
    TEXT = "text"
    NAME = "name"
    ADDRESS = "address"
    DATE = "date"
    NUMBER = "number"
    AADHAAR = "aadhaar"
    PAN = "pan"
    IFSC = "ifsc"
    MOBILE = "mobile"
    PIN = "pin"
    EMAIL = "email"
    ACCOUNT_NUMBER = "account_number"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    SELECT = "select"


# Values of these types never reach the LLM or the logs; they are collected by deterministic code.
SENSITIVE_TYPES: frozenset[FieldType] = frozenset(
    {
        FieldType.AADHAAR,
        FieldType.PAN,
        FieldType.MOBILE,
        FieldType.ACCOUNT_NUMBER,
        FieldType.DATE,  # date of birth is the common date on these forms
    }
)


def is_sensitive(field_type: FieldType) -> bool:
    return field_type in SENSITIVE_TYPES
