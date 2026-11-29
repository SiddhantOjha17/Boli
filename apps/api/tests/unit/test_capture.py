from datetime import date

import pytest

from sunke.forms.field_types import FieldType
from sunke.forms.schema import BBox, FormField
from sunke.session.capture import capture, is_code_field, speakable
from sunke.validators.identifiers import verhoeff_check_digit
from sunke.validators.result import Reason

TODAY = date(2026, 11, 29)
AADHAAR = "23456789012" + verhoeff_check_digit("23456789012")


def field(ftype: FieldType) -> FormField:
    return FormField(id="f", label="x", type=ftype, page=0, bbox=BBox(x0=0, y0=0, x1=10, y1=10))


def test_a_spoken_aadhaar_in_hindi_words_is_captured_and_validated() -> None:
    words = " ".join(
        {
            "0": "शून्य",
            "1": "एक",
            "2": "दो",
            "3": "तीन",
            "4": "चार",
            "5": "पाँच",
            "6": "छह",
            "7": "सात",
            "8": "आठ",
            "9": "नौ",
        }[d]
        for d in AADHAAR
    )
    result = capture(field(FieldType.AADHAAR), words, "hi", today=TODAY)
    assert result is not None
    assert result.ok
    assert result.value == AADHAAR


def test_digits_with_filler_words_still_capture() -> None:
    spaced = f"मेरा आधार {AADHAAR[:4]} {AADHAAR[4:8]} {AADHAAR[8:]} है"
    result = capture(field(FieldType.AADHAAR), spaced, "hi", today=TODAY)
    assert result is not None
    assert result.value == AADHAAR


def test_a_wrong_checksum_is_reported_with_its_reason() -> None:
    wrong = AADHAAR[:-1] + str((int(AADHAAR[-1]) + 1) % 10)
    result = capture(field(FieldType.AADHAAR), wrong, "en", today=TODAY)
    assert result is not None
    assert not result.ok
    assert result.reason is Reason.BAD_CHECKSUM


def test_no_digits_means_not_an_attempt_so_the_caller_can_treat_it_as_a_command() -> None:
    assert capture(field(FieldType.AADHAAR), "मेरे पास नहीं है", "hi", today=TODAY) is None
    assert capture(field(FieldType.DATE), "मुझे याद नहीं", "hi", today=TODAY) is None
    assert capture(field(FieldType.EMAIL), "मेरा ईमेल नहीं है", "hi", today=TODAY) is None
    assert capture(field(FieldType.PAN), "no", "en", today=TODAY) is None


def test_mobile_and_pin() -> None:
    mobile = capture(field(FieldType.MOBILE), "98765 43210", "en", today=TODAY)
    assert mobile is not None
    assert mobile.value == "9876543210"
    pin = capture(field(FieldType.PIN), "one one zero zero zero one", "en", today=TODAY)
    assert pin is not None
    assert pin.value == "110001"


def test_dates_from_real_stt_output_and_missing_parts() -> None:
    ok = capture(field(FieldType.DATE), "15 मार्च 1980।", "hi", today=TODAY)
    assert ok is not None
    assert ok.value == "1980-03-15"
    partial = capture(field(FieldType.DATE), "March 1980", "en", today=TODAY)
    assert partial is not None
    assert not partial.ok
    assert partial.reason is Reason.NOT_A_DATE


def test_a_birth_date_cannot_be_in_the_future() -> None:
    future = capture(field(FieldType.DATE), "1/1/2030", "en", today=TODAY, is_birth_date=True)
    assert future is not None
    assert future.reason is Reason.FUTURE_DATE
    other = capture(field(FieldType.DATE), "1/1/2030", "en", today=TODAY, is_birth_date=False)
    assert other is not None
    assert other.ok


def test_pan_ifsc_email_numbers() -> None:
    pan = capture(field(FieldType.PAN), "abcpe 1234 f", "en", today=TODAY)
    assert pan is not None
    assert pan.value == "ABCPE1234F"
    ifsc = capture(field(FieldType.IFSC), "SBIN 0001234", "en", today=TODAY)
    assert ifsc is not None
    assert ifsc.value == "SBIN0001234"
    email = capture(
        field(FieldType.EMAIL), "ram dot kumar at the rate gmail dot com", "en", today=TODAY
    )
    assert email is not None
    assert email.value == "ram.kumar@gmail.com"
    amount = capture(field(FieldType.NUMBER), "₹ 1,20,000", "en", today=TODAY)
    assert amount is not None
    assert amount.value == "120000"


@pytest.mark.parametrize(
    "ftype", [FieldType.NAME, FieldType.TEXT, FieldType.ADDRESS, FieldType.RADIO]
)
def test_free_text_and_choice_fields_are_never_handled_here(ftype: FieldType) -> None:
    assert not is_code_field(field(ftype))
    assert capture(field(ftype), "राम कुमार 12345", "hi", today=TODAY) is None


def test_speakable_forms() -> None:
    assert (
        speakable(field(FieldType.AADHAAR), AADHAAR)
        == f"{AADHAAR[:4]} {AADHAAR[4:8]} {AADHAAR[8:]}"
    )
    assert speakable(field(FieldType.DATE), "1980-03-15") == "15/3/1980"
    assert speakable(field(FieldType.PAN), "ABCPE1234F") == "A B C P E 1 2 3 4 F"
    assert speakable(field(FieldType.NAME), "राम") == "राम"
