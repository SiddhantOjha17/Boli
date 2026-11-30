"""What the agent says, in the person's language: the structured outputs and their cache.

Spoken lines are generated once per (form, field, language) or per language and cached, so the
voice loop pays for a model call only to understand what the person said, not to phrase fixed
lines. Lines that must contain a value use a `{value}` placeholder that code fills in: a number
the person gave is never sent to the model that writes the line.
"""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from pydantic import BaseModel, Field, model_validator

NARRATION_VERSION = 3  # bump to regenerate every cached field question after changing prompts
PHRASES_VERSION = 4  # the same, for the fixed lines (greeting, confirmations, errors)


class FieldBrief(BaseModel):
    """How to introduce one form field to the person."""

    label: str = Field(description="The field's name in the person's language, 1-4 words")
    explanation: str = Field(
        description="One or two short sentences in plain words saying what this field is and "
        "where to find the information (e.g. 'the person who gets the money if something "
        "happens to you'). Empty string if the field is obvious."
    )
    question: str = Field(description="One short spoken question asking for this field")
    option_labels: list[str] = Field(
        default_factory=lambda: [],
        description="The form's options translated into the person's language, same order",
    )
    documents: list[str] = Field(
        default_factory=lambda: [],
        description="Documents the person should have at hand to answer, e.g. 'Aadhaar card'; "
        "empty if none",
    )
    applicant_fills: bool = Field(
        default=True,
        description=(
            "False if the applicant should NOT fill this: a form or serial number, a reference "
            "number, anything marked for office, bank or official use, or a date the office "
            "fills in when processing. True for everything the applicant answers about "
            "themselves."
        ),
    )
    is_birth_date: bool = Field(
        default=False, description="True only if this field asks for the person's date of birth"
    )


class Phrases(BaseModel):
    """Fixed lines for one language. Each is a complete, polite spoken sentence."""

    confirm_value: str = Field(
        description=(
            "Repeat back what the person wrote and ask if it is right, for example 'You wrote "
            "{value}. Is that correct?'. Must contain {value}. They typed or dictated it into a "
            "text box, so never say 'I heard'"
        )
    )
    greeting: str = Field(
        description=(
            "Greet the person and ask what they need help with today; they can write it, or "
            "show the form they were given"
        )
    )
    not_understood: str = Field(description=("Sorry, I did not understand; please write it again"))
    invalid_wrong_length: str = Field(
        description=(
            "That has the wrong number of digits; please check the document and write it again"
        )
    )
    invalid_not_digits: str = Field(
        description=("That has something that is not a digit; please write the digits only")
    )
    invalid_bad_checksum: str = Field(
        description=(
            "That number does not look right; please check the card and write it again carefully"
        )
    )
    invalid_bad_format: str = Field(
        description=("That is not in the right form; please write it again")
    )
    invalid_date: str = Field(
        description=("I could not read the date; please write day, month and year")
    )
    ask_which_field: str = Field(description=("Which one do you want to change?"))
    options_intro: str = Field(description=("Introduces a list of choices, e.g. 'Choose one:'"))
    offer_skip: str = Field(
        description=("This is not working. Do you want to leave it blank and move on?")
    )
    skip_ack: str = Field(description=("Okay, we will leave this blank"))
    readback_intro: str = Field(
        description=("Now I will read back everything you entered, so you can check it")
    )
    readback_item: str = Field(description=("One item read back; must contain {label} and {value}"))
    readback_blank: str = Field(description=("One item left blank; must contain {label}"))
    readback_ask: str = Field(
        description=("Is everything correct? Reply yes, or tell me which one to change")
    )
    skipped_notice: str = Field(
        description=(
            "Tell the person that some boxes are not for them to fill. Must contain {items}"
        )
    )
    reason_photo: str = Field(description=("the photograph box"))
    reason_signature: str = Field(description=("the signature box"))
    reason_office_use: str = Field(description=("the boxes for office use"))
    documents_intro: str = Field(
        description=("Keep these documents ready to attach. Must contain {items}")
    )
    form_ready: str = Field(
        description=(
            "Your form is ready; print it, check it, and sign it yourself. Say that "
            "all details have been deleted"
        )
    )
    form_lookup_failed: str = Field(
        description=(
            "Sorry, I could not find that form online. Ask the person to photograph the form "
            "or upload the file, or to tell you the name of a different form"
        )
    )
    yes_word: str = Field(description=("the word yes"))
    no_word: str = Field(description=("the word no"))
    still_required: str = Field(
        description=("These required boxes are empty: {items}. Do you want to fill them now?")
    )

    @model_validator(mode="after")
    def _placeholders_present(self) -> Phrases:
        needs = {
            "confirm_value": ("{value}",),
            "readback_item": ("{label}", "{value}"),
            "readback_blank": ("{label}",),
            "skipped_notice": ("{items}",),
            "documents_intro": ("{items}",),
            "still_required": ("{items}",),
        }
        for name, placeholders in needs.items():
            text = getattr(self, name)
            for ph in placeholders:
                if ph not in text:
                    raise ValueError(f"{name} must contain {ph}")
        return self


class NarrationCache:
    """SQLite cache of generated lines. Holds only blank-form phrasing, never anything a person
    said."""

    def __init__(self, path: Path | str = ":memory:") -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS narration (key TEXT PRIMARY KEY, json TEXT NOT NULL)"
            )
            self._db.commit()

    def get(self, key: str) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT json FROM narration WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def put(self, key: str, value_json: str) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO narration (key, json) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET json = excluded.json",
                (key, value_json),
            )
            self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()


def brief_key(form_id: str, field_id: str, language_id: str) -> str:
    return f"v{NARRATION_VERSION}:brief:{form_id}:{field_id}:{language_id}"


def phrases_key(language_id: str) -> str:
    return f"v{PHRASES_VERSION}:phrases:{language_id}"
