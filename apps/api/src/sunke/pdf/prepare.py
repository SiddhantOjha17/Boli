"""Turning what the person said into what gets written on the form (M4.5).

The person speaks one language and the form is printed in another, so values are converted per
field type: names and addresses are transliterated (sounds, not meaning), free text is translated,
and numbers, dates and codes are formatted the way a form expects. Anything converted across
languages is flagged for the person to confirm, because a machine converted it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sunke.adapters.text.base import Translator, Transliterator
from sunke.adapters.text.checked import transliterate_checked
from sunke.config.languages import Language
from sunke.forms.field_types import FieldType
from sunke.forms.schema import FormField
from sunke.pdf.writer import FieldFill
from sunke.text import detect_script
from sunke.validators.digits import ascii_digits

_CODE_TYPES = {
    FieldType.AADHAAR,
    FieldType.MOBILE,
    FieldType.PIN,
    FieldType.ACCOUNT_NUMBER,
    FieldType.NUMBER,
}


@dataclass(frozen=True)
class PreparedFill:
    fill: FieldFill
    text: str  # what will be written (for the read-back screen)
    converted: bool  # changed language or script, so the person should confirm it
    confident: bool  # False when the conversion itself was doubtful
    reason: str | None = None


def format_date(iso: str, comb: int | None) -> str:
    """ISO date -> what boxes expect: DDMMYYYY for 8 boxes, otherwise DD/MM/YYYY."""
    parsed = date.fromisoformat(iso)
    if comb == 8:
        return f"{parsed.day:02d}{parsed.month:02d}{parsed.year:04d}"
    return f"{parsed.day:02d}/{parsed.month:02d}/{parsed.year:04d}"


def _block_letters(text: str, field: FormField) -> str:
    """Boxed (comb) fields on Indian forms are filled in capitals when written in Latin."""
    return text.upper() if field.comb and detect_script(text) == "LATIN" else text


async def prepare_fill(
    field: FormField,
    answer: str,
    *,
    user: Language,
    form: Language,
    english: Language,
    transliterator: Transliterator,
    translator: Translator,
) -> PreparedFill:
    """`answer` is the validated canonical value (digits only, ISO date, option label, ...)."""
    same_language = user.id == form.id

    if field.type is FieldType.DATE:
        text = format_date(answer, field.comb)
        return PreparedFill(FieldFill(text=text), text, False, True)

    if field.type in _CODE_TYPES:
        text = ascii_digits(answer)
        return PreparedFill(FieldFill(text=text), text, False, True)

    if field.type in (FieldType.PAN, FieldType.IFSC):
        text = answer.upper()
        return PreparedFill(FieldFill(text=text), text, False, True)

    if field.type is FieldType.EMAIL:
        return PreparedFill(FieldFill(text=answer), answer, False, True)

    if field.type in (FieldType.RADIO, FieldType.SELECT):
        return PreparedFill(FieldFill(choice=answer), answer, False, True)

    if field.type is FieldType.CHECKBOX:
        return PreparedFill(
            FieldFill(checked=answer.lower() in ("yes", "true", "1")), answer, False, True
        )

    # NAME, ADDRESS, TEXT: written in the form's language
    if same_language or detect_script(answer) == form.script:
        text = _block_letters(answer, field)
        return PreparedFill(FieldFill(text=text), text, False, True)

    if field.type in (FieldType.NAME, FieldType.ADDRESS):
        result = await transliterate_checked(transliterator, answer, user, form, english)
        text = _block_letters(result.text, field)
        return PreparedFill(FieldFill(text=text), text, True, result.confident, result.reason)

    translated = await translator.translate(answer, user, form)
    text = _block_letters(translated, field)
    return PreparedFill(FieldFill(text=text), text, True, True)
