"""Fonts for writing answers onto forms: one Noto Sans per script (SIL Open Font License)."""

from __future__ import annotations

from pathlib import Path

FONT_DIR = Path(__file__).parent / "fonts"

# Unicode script name (as in the language registry) -> font file stem.
_SCRIPT_FONTS = {
    "LATIN": "NotoSans",
    "DEVANAGARI": "NotoSansDevanagari",
    "TAMIL": "NotoSansTamil",
    "BENGALI": "NotoSansBengali",
    "TELUGU": "NotoSansTelugu",
    "KANNADA": "NotoSansKannada",
    "MALAYALAM": "NotoSansMalayalam",
    "GUJARATI": "NotoSansGujarati",
    "GURMUKHI": "NotoSansGurmukhi",
    "ORIYA": "NotoSansOriya",
}
LATIN_FONT = "NotoSans"


class UnsupportedScriptError(ValueError):
    pass


def font_stem_for_script(script: str) -> str:
    try:
        return _SCRIPT_FONTS[script]
    except KeyError:
        raise UnsupportedScriptError(f"no font for script {script!r}") from None


def font_path(stem: str) -> Path:
    path = FONT_DIR / f"{stem}.ttf"
    if not path.exists():
        raise FileNotFoundError(path)
    return path


def supported_scripts() -> frozenset[str]:
    return frozenset(_SCRIPT_FONTS)
