"""Errors shared by all external-service adapters."""

from __future__ import annotations


class ProviderError(RuntimeError):
    """An external provider (Sarvam, Wispr, Claude) failed or rejected a request."""

    def __init__(
        self, provider: str, message: str, *, status: int | None = None, transient: bool = False
    ) -> None:
        super().__init__(f"{provider}: {message}" + (f" (HTTP {status})" if status else ""))
        self.provider = provider
        self.status = status
        self.transient = transient


class UnsupportedLanguageError(ProviderError):
    """The provider cannot handle the requested language (known in advance, no call made)."""

    def __init__(self, provider: str, language_id: str) -> None:
        super().__init__(provider, f"language {language_id!r} is not supported")
        self.language_id = language_id


class AudioFormatError(ValueError):
    """Audio is not in the format a provider requires (16 kHz mono 16-bit PCM WAV)."""
