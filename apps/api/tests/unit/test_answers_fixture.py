from sunke.config.languages import get_registry
from sunke.evaluation.answers import ALL_KINDS, load_answers


def test_every_registry_language_has_every_answer_kind() -> None:
    answers = load_answers()
    for lang in get_registry().speakable():
        for kind in ALL_KINDS:
            assert answers.text_for(lang.id, kind).strip(), (lang.id, kind)


def test_answers_only_cover_known_languages() -> None:
    known = {lang.id for lang in get_registry().languages}
    assert set(load_answers().language_ids()) <= known


def test_perfect_transcripts_score_one() -> None:
    answers = load_answers()
    assert answers.score("hi", "name", "राम कुमार") == 1.0
    assert answers.score("hi", "number", "9876543210") == 1.0
    assert answers.score("hi", "date", "15 मार्च 1980") == 1.0


def test_wrong_number_scores_zero() -> None:
    assert load_answers().score("hi", "number", "9876543211") == 0.0
