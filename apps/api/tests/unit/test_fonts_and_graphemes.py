import pytest

from sunke.config.languages import get_registry
from sunke.pdf.fonts import (
    UnsupportedScriptError,
    font_path,
    font_stem_for_script,
    supported_scripts,
)
from sunke.pdf.writer import graphemes


def test_every_registry_script_has_an_installed_font() -> None:
    for lang in get_registry().languages:
        assert font_path(font_stem_for_script(lang.script)).stat().st_size > 10_000, lang.id


def test_all_registry_scripts_are_supported() -> None:
    assert {lang.script for lang in get_registry().languages} <= supported_scripts()


def test_unknown_script_is_a_clear_error() -> None:
    with pytest.raises(UnsupportedScriptError, match="CYRILLIC"):
        font_stem_for_script("CYRILLIC")


def test_graphemes_keep_indic_conjuncts_together() -> None:
    assert graphemes("क्ष") == ["क्ष"]
    assert graphemes("श्रीमती") == ["श्री", "म", "ती"]
    assert graphemes("राम") == ["रा", "म"]
    assert graphemes("ராம்") == ["ரா", "ம்"]


def test_graphemes_of_plain_text() -> None:
    assert graphemes("AB 12") == ["A", "B", " ", "1", "2"]
    assert graphemes("") == []
