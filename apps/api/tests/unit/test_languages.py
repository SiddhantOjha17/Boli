from pathlib import Path

import pytest
from pydantic import ValidationError

from sunke.config.languages import (
    LanguageRegistry,
    UnknownLanguageError,
    get_registry,
    load_registry,
)


def test_registry_loads_and_has_confirmed_launch_languages() -> None:
    registry = get_registry()
    for language_id in ("hi", "en", "ta", "bn"):
        assert registry.get(language_id).status == "confirmed"


def test_every_language_has_unique_id_and_own_script_name() -> None:
    registry = get_registry()
    ids = [lang.id for lang in registry.languages]
    assert len(ids) == len(set(ids))
    for lang in registry.languages:
        assert lang.name.strip()


def test_urdu_is_not_offered_because_sarvam_cannot_speak_it() -> None:
    with pytest.raises(UnknownLanguageError):
        get_registry().get("ur")


def test_unlisted_wispr_languages_are_flagged_not_supported() -> None:
    marathi = get_registry().get("mr")
    assert marathi.wispr_code is None
    assert not marathi.wispr_supported
    assert marathi.status == "to_test"


def test_speakable_requires_tts_and_stt() -> None:
    assert all(lang.tts and lang.stt_sarvam for lang in get_registry().speakable())


def test_duplicate_ids_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "languages.yaml"
    entry = (
        "{id: hi, script: DEVANAGARI, name: x, english_name: Hindi, sarvam_code: hi-IN, "
        "wispr_code: hi, tts: true, stt_sarvam: true, status: confirmed}"
    )
    path.write_text(f"languages:\n  - {entry}\n  - {entry}\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="duplicate language ids"):
        load_registry(path)


def test_registry_is_immutable() -> None:
    registry: LanguageRegistry = get_registry()
    with pytest.raises(ValidationError):
        registry.languages = ()  # pyright: ignore[reportAttributeAccessIssue]
