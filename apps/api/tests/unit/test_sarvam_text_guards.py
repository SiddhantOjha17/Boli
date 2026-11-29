"""Guards that return before any network call, so they need no service."""

from sunke.adapters.text.sarvam import SarvamText
from sunke.config.languages import get_registry

REG = get_registry()


async def test_text_already_in_target_script_is_not_transliterated() -> None:
    text = SarvamText("unused", "http://127.0.0.1:9")  # unreachable: proves no call is made
    assert await text.transliterate("राम कुमार", REG.get("hi"), REG.get("hi")) == "राम कुमार"
    assert await text.transliterate("राम कुमार", REG.get("en"), REG.get("mr")) == "राम कुमार"
    await text.aclose()


async def test_empty_text_and_same_language_translation_are_returned_unchanged() -> None:
    text = SarvamText("unused", "http://127.0.0.1:9")
    assert await text.translate("", REG.get("en"), REG.get("ta")) == ""
    assert await text.translate("hello", REG.get("en"), REG.get("en")) == "hello"
    await text.aclose()
