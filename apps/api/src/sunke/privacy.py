"""Keeping sensitive values out of logs and out of LLM requests (milestone M2.5).

Two layers, because either alone can miss:
  1. Exact values: whatever the session engine registers (an Aadhaar the user just gave) is
     removed wherever it appears, in any spacing.
  2. Patterns: anything that *looks* like an Aadhaar/account/mobile number, a PAN or an email is
     removed even if nobody registered it (e.g. a number echoed back inside an error message).
"""

from __future__ import annotations

import logging
import re
import threading

from sunke.validators.digits import ascii_digits

REDACTED = "[redacted]"

# 9 to 18 digits, optionally separated by single spaces or dashes: covers Aadhaar, mobile
# numbers and bank account numbers, written plainly or in groups.
_LONG_NUMBER = re.compile(r"(?<!\d)\d(?:[ -]?\d){8,17}(?!\d)")
_PAN = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{5}\d{4}[A-Za-z](?![A-Za-z0-9])")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")


class SensitiveDataError(RuntimeError):
    """Raised when sensitive data was about to be sent somewhere it must not go."""


class Redactor:
    """Thread-safe store of values to hide, plus the pattern rules."""

    def __init__(self) -> None:
        self._values: set[str] = set()
        self._lock = threading.Lock()

    def register(self, value: str) -> None:
        """Hide this exact value wherever it appears from now on. Ignores values under 4 chars."""
        cleaned = value.strip()
        if len(cleaned) >= 4:
            with self._lock:
                self._values.add(cleaned)

    def forget(self, value: str) -> None:
        with self._lock:
            self._values.discard(value.strip())

    def clear(self) -> None:
        with self._lock:
            self._values.clear()

    def _known(self) -> list[str]:
        with self._lock:
            return sorted(self._values, key=len, reverse=True)

    def contains_sensitive(self, text: str) -> bool:
        return self.redact(text) != ascii_digits(text)

    def redact(self, text: str) -> str:
        result = ascii_digits(text)
        for value in self._known():
            result = re.sub(re.escape(ascii_digits(value)), REDACTED, result, flags=re.IGNORECASE)
            digits = re.sub(r"\D", "", ascii_digits(value))
            if len(digits) >= 6:
                # the same digits written with spaces or dashes between them
                spaced = r"[ -]?".join(digits)
                result = re.sub(rf"(?<!\d){spaced}(?!\d)", REDACTED, result)
        result = _LONG_NUMBER.sub(REDACTED, result)
        result = _PAN.sub(REDACTED, result)
        return _EMAIL.sub(REDACTED, result)

    def ensure_clean(self, text: str, *, destination: str) -> None:
        """Raise if `text` holds anything this redactor would hide. Call before sending text to an
        LLM: the failure is loud on purpose, because the alternative is a silent privacy leak."""
        if self.redact(text) != ascii_digits(text):
            raise SensitiveDataError(f"sensitive data was about to be sent to {destination}")


# One process-wide instance: sessions register values here, the logging formatter reads it.
redactor = Redactor()


class RedactingFormatter(logging.Formatter):
    """Formats a record normally (message, arguments, traceback), then redacts the whole text."""

    def __init__(self, fmt: str | None = None, *, hider: Redactor = redactor) -> None:
        super().__init__(fmt)
        self._hider = hider

    def format(self, record: logging.LogRecord) -> str:
        return self._hider.redact(super().format(record))


def install_log_redaction(logger: logging.Logger | None = None) -> None:
    """Make every handler on `logger` (default: the root logger) redact what it writes."""
    target = logger or logging.getLogger()
    for handler in target.handlers:
        previous = handler.formatter
        fmt = previous._fmt if previous is not None else None  # pyright: ignore[reportPrivateUsage]
        handler.setFormatter(RedactingFormatter(fmt))
