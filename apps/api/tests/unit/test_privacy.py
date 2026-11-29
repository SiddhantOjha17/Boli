import io
import logging

import pytest

from sunke.privacy import (
    REDACTED,
    RedactingFormatter,
    Redactor,
    SensitiveDataError,
    install_log_redaction,
)

AADHAAR = "234567890124"  # shape only; not a real person's number
PAN = "ABCPE1234F"


def test_long_numbers_are_hidden_without_being_registered() -> None:
    r = Redactor()
    assert r.redact(f"aadhaar {AADHAAR} ok") == f"aadhaar {REDACTED} ok"
    assert r.redact("call 98765 43210 now") == f"call {REDACTED} now"
    assert r.redact("acct 1234-5678-9012-3456") == f"acct {REDACTED}"


def test_short_numbers_and_normal_text_are_left_alone() -> None:
    r = Redactor()
    text = "pin 110001, age 46, amount 1500, question 3 of 12"
    assert r.redact(text) == text


def test_pan_and_email_are_hidden() -> None:
    r = Redactor()
    assert r.redact(f"pan {PAN}") == f"pan {REDACTED}"
    assert r.redact("mail ram.kumar@example.com please") == f"mail {REDACTED} please"


def test_native_script_digits_are_hidden_too() -> None:
    assert Redactor().redact("९८७६५४३२१०") == REDACTED


def test_registered_values_are_hidden_in_any_spacing() -> None:
    r = Redactor()
    r.register("1980-03-15")
    r.register("123456")  # a 6-digit secret that no pattern would catch
    assert r.redact("dob 1980-03-15") == f"dob {REDACTED}"
    assert r.redact("code 123456") == f"code {REDACTED}"
    assert r.redact("code 123 456") == f"code {REDACTED}"
    assert r.redact("code 12-34-56") == f"code {REDACTED}"


def test_forgetting_a_value_stops_hiding_it() -> None:
    r = Redactor()
    r.register("Ramkumar Singh")
    assert REDACTED in r.redact("name Ramkumar Singh")
    r.forget("Ramkumar Singh")
    assert r.redact("name Ramkumar Singh") == "name Ramkumar Singh"


def test_tiny_values_are_not_registered() -> None:
    r = Redactor()
    r.register("ab")
    assert r.redact("ab cd") == "ab cd"


def test_ensure_clean_raises_before_sensitive_data_leaves() -> None:
    r = Redactor()
    r.ensure_clean("Field: father's name. Value: <provided>", destination="claude")
    with pytest.raises(SensitiveDataError, match="claude"):
        r.ensure_clean(f"Aadhaar is {AADHAAR}", destination="claude")


def _logger_with_stream() -> tuple[logging.Logger, io.StringIO, Redactor]:
    hider = Redactor()
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(RedactingFormatter("%(levelname)s %(message)s", hider=hider))
    logger = logging.getLogger(f"test.{id(stream)}")
    logger.handlers = [handler]
    logger.propagate = False
    logger.setLevel(logging.DEBUG)
    return logger, stream, hider


def test_log_lines_never_contain_sensitive_values() -> None:
    logger, stream, hider = _logger_with_stream()
    hider.register("Ram Kumar Verma")
    logger.info("user said %s and name %s", AADHAAR, "Ram Kumar Verma")
    logger.warning(f"pan was {PAN}")
    out = stream.getvalue()
    assert AADHAAR not in out
    assert PAN not in out
    assert "Ram Kumar Verma" not in out
    assert out.count(REDACTED) == 3


def test_tracebacks_are_redacted_too() -> None:
    logger, stream, _ = _logger_with_stream()
    try:
        raise ValueError(f"bad aadhaar {AADHAAR}")
    except ValueError:
        logger.exception("validation blew up")
    assert AADHAAR not in stream.getvalue()
    assert "validation blew up" in stream.getvalue()


def test_install_wraps_existing_handlers() -> None:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger = logging.getLogger("test.install")
    logger.handlers = [handler]
    logger.propagate = False
    install_log_redaction(logger)
    logger.error("number %s", AADHAAR)
    assert AADHAAR not in stream.getvalue()
