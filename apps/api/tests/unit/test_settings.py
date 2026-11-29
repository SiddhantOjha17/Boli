import pytest

from sunke.config.settings import MissingSettingError, Settings


def test_missing_secret_names_the_variable() -> None:
    settings = Settings(_env_file=None, sarvam_api_key=None)  # pyright: ignore[reportCallIssue]
    with pytest.raises(MissingSettingError, match="SARVAM_API_KEY"):
        settings.require("sarvam_api_key")


def test_blank_secret_is_treated_as_missing() -> None:
    settings = Settings(_env_file=None, anthropic_api_key="   ")  # pyright: ignore[reportCallIssue, reportArgumentType]
    with pytest.raises(MissingSettingError, match="ANTHROPIC_API_KEY"):
        settings.require("anthropic_api_key")


def test_secret_is_returned_when_set_and_hidden_in_repr() -> None:
    settings = Settings(_env_file=None, wispr_api_key="s3cret-value")  # pyright: ignore[reportCallIssue, reportArgumentType]
    assert settings.require("wispr_api_key") == "s3cret-value"
    assert "s3cret-value" not in repr(settings)


def test_model_defaults_match_the_plan() -> None:
    settings = Settings(_env_file=None)  # pyright: ignore[reportCallIssue]
    assert settings.claude_voice_model == "claude-haiku-5-5"
    assert settings.claude_vision_model == "claude-sonnet-5-5"
    assert settings.stt_provider == "sarvam"
