"""Application settings, loaded from the environment and a repo-root `.env` file.

Secrets are only ever read from the environment. Nothing here has a default for a key,
so a missing key fails loudly at the point it is needed, not silently at import time.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[5]

SecretName = Literal["sarvam_api_key", "anthropic_api_key"]


def _is_unset(value: str) -> bool:
    """Empty, or the placeholder copied from .env.example ("your-...")."""
    cleaned = value.strip()
    return not cleaned or cleaned.lower().startswith("your-")


class MissingSettingError(RuntimeError):
    """Raised when a required secret or setting is not configured."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    sarvam_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None

    # Model identifiers are configuration, not code: they change faster than the code does.
    claude_voice_model: str = "claude-haiku-5-5"
    claude_vision_model: str = "claude-sonnet-5-5"

    sarvam_base_url: str = "https://api.sarvam.ai"

    def require(self, name: SecretName) -> str:
        """Return a secret's value, or raise a clear error naming the env var to set."""
        value: SecretStr | None = getattr(self, name)
        if value is None or _is_unset(value.get_secret_value()):
            raise MissingSettingError(
                f"{name.upper()} is not set. Add it to {REPO_ROOT / '.env'} (see .env.example)."
            )
        return value.get_secret_value()


@lru_cache
def get_settings() -> Settings:
    return Settings()
