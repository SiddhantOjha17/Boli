"""Recognising a plain yes or no without asking a language model.

"Yes" and "no" are the most common answers in the conversation (every confirmation), and reading
one word with a model costs over a second. When the whole utterance is made of yes-words or of
no-words, code decides; anything else (a mixed or longer sentence) goes to the interpreter.
"""

from __future__ import annotations

import unicodedata

from sunke.session.agents import Intent
from sunke.text import tokenize

_YES = {
    "en": "yes yeah yep yup ok okay correct right sure fine",
    "hi": "हाँ हां हाँजी जी सही ठीक बिल्कुल हांजी",
    "mr": "हो होय बरोबर बरं ठीक हां हाँ",
    "ta": "ஆம் ஆமாம் சரி சரியாக",
    "bn": "হ্যাঁ হাঁ ঠিক ঠিকআছে",
    "te": "అవును సరే సరైనది",
    "kn": "ಹೌದು ಸರಿ",
    "ml": "അതെ ശരി ശരിയാണ്",
    "gu": "હા સાચું સાચી બરાબર",
    "pa": "ਹਾਂ ਹਾਂਜੀ ਠੀਕ ਸਹੀ",
    "or": "ହଁ ହଁ ଠିକ୍ ଠିକ",
}
_NO = {
    "en": "no nope nah wrong incorrect",
    "hi": "नहीं नही ना गलत",
    "mr": "नाही नको चूक चुकीचे",
    "ta": "இல்லை இல்லே தவறு",
    "bn": "না নয় ভুল",
    "te": "కాదు లేదు తప్పు",
    "kn": "ಇಲ್ಲ ಅಲ್ಲ ತಪ್ಪು",
    "ml": "അല്ല ഇല്ല തെറ്റ്",
    "gu": "ના નહીં ખોટું",
    "pa": "ਨਹੀਂ ਨਾ ਗਲਤ",
    "or": "ନା ନାହିଁ ଭୁଲ",
}
_FILLER = {"जी", "please", "सर", "ji", "बस", "भी", "है"}  # "जी हाँ", "ठीक है", "yes please"


def _words(words: str) -> set[str]:
    return {unicodedata.normalize("NFC", w.lower()) for w in words.split()}


def _sets(language_id: str) -> tuple[set[str], set[str]]:
    yes = _words(_YES["en"]) | _words(_YES.get(language_id, ""))
    no = _words(_NO["en"]) | _words(_NO.get(language_id, ""))
    return yes, no


def quick_intent(utterance: str, language_id: str) -> Intent | None:
    """YES or NO if the utterance is nothing but yes-words (or nothing but no-words), else None."""
    yes, no = _sets(language_id)
    tokens = [unicodedata.normalize("NFC", t.lower()) for t in tokenize(utterance)]
    content = [t for t in tokens if t not in _FILLER]
    if not content or len(content) > 3:
        return None
    if all(t in yes for t in content):
        return Intent.YES
    if all(t in no for t in content):
        return Intent.NO
    return None
