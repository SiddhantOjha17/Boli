from sunke.text import normalize, tokenize


def test_indic_words_are_not_split_at_vowel_signs() -> None:
    assert tokenize("कुमार रामपुर") == ["कुमार", "रामपुर"]
    assert tokenize("தமிழ் நாடு") == ["தமிழ்", "நாடு"]
    assert tokenize("മാർച്ച്") == ["മാർച്ച്"]


def test_punctuation_including_the_danda_separates_words() -> None:
    assert tokenize("राम,कुमार।") == ["राम", "कुमार"]
    assert tokenize("Ram-Kumar.") == ["Ram", "Kumar"]


def test_joiners_stay_inside_words() -> None:
    word = "क्‍ष"
    assert tokenize(word) == [word]


def test_normalize_keeps_vowel_signs() -> None:
    assert normalize("  राम,  कुमार। ") == "राम कुमार"
    assert normalize("राम") != normalize("रम")  # the bug this module exists to prevent


def test_empty_and_symbol_only_text() -> None:
    assert tokenize("") == []
    assert tokenize("।,.-") == []


def test_detect_script_by_majority_letter() -> None:
    from sunke.text import detect_script

    assert detect_script("राम कुमार") == "DEVANAGARI"
    assert detect_script("ராம் குமார்") == "TAMIL"
    assert detect_script("Ram Kumar") == "LATIN"
    assert detect_script("Ram राम कुमार") == "DEVANAGARI"
    assert detect_script("1234 ,.") is None


def test_every_registry_language_has_a_script_matching_its_own_name() -> None:
    from sunke.config.languages import get_registry
    from sunke.text import detect_script

    for lang in get_registry().languages:
        assert detect_script(lang.name) == lang.script, lang.id
