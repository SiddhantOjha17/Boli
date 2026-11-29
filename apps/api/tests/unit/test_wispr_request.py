import base64
from typing import cast

import pytest

from sunke.adapters.errors import UnsupportedLanguageError
from sunke.adapters.stt.base import SttContext
from sunke.adapters.stt.wispr import WisprSTT
from sunke.config.languages import get_registry
from tests.helpers import make_wav


def test_request_forces_exactly_one_language() -> None:
    wav = make_wav(0.3)
    body = WisprSTT.build_request(wav, get_registry().get("ta"), None)
    assert body["language"] == ["ta"]
    assert base64.b64decode(str(body["audio"])) == wav


def test_field_context_goes_into_conversation_and_dictionary() -> None:
    context = SttContext(question="आपका नाम क्या है?", hints=("Ram Kumar", "Rampur"))
    body = WisprSTT.build_request(make_wav(0.3), get_registry().get("hi"), context)
    wispr_context = body["context"]
    assert isinstance(wispr_context, dict)
    assert wispr_context["dictionary_context"] == ["Ram Kumar", "Rampur"]
    conversation = cast("dict[str, object]", wispr_context["conversation"])
    assert conversation["messages"] == [{"role": "assistant", "content": "आपका नाम क्या है?"}]


def test_no_context_means_no_optional_fields() -> None:
    body = WisprSTT.build_request(make_wav(0.3), get_registry().get("hi"), None)
    assert body["context"] == {"app": {"type": "ai"}}


def test_language_wispr_does_not_list_is_rejected_before_any_call() -> None:
    with pytest.raises(UnsupportedLanguageError, match="'mr'"):
        WisprSTT.build_request(make_wav(0.3), get_registry().get("mr"), None)
