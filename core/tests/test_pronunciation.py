import pytest

from syllabify_core import (
    InvalidWordError,
    PronunciationNotFoundError,
    evaluate_builtin_corpus,
    syllabify_arpabet_alternatives,
    transcribe_word,
)


def test_transcribes_a_known_word():
    result = transcribe_word("beautiful")

    assert result.word == "beautiful"
    assert result.ipa
    assert "*" not in result.ipa
    assert result.syllabified_ipa == "ˈbju.tə.fəl"
    assert [syllable.cv_pattern for syllable in result.syllables] == [
        "CCV",
        "CV",
        "CVC",
    ]
    assert [syllable.arpabet_phonemes for syllable in result.syllables] == [
        ("b", "y", "uw1"),
        ("t", "ah0"),
        ("f", "ah0", "l"),
    ]


def test_normalizes_case_and_surrounding_whitespace():
    result = transcribe_word("  Beautiful  ")

    assert result.word == "beautiful"
    assert result.ipa


@pytest.mark.parametrize("word", ["", "two words", "word!", "123"])
def test_rejects_input_that_is_not_one_english_word(word):
    with pytest.raises(InvalidWordError):
        transcribe_word(word)


def test_rejects_words_without_a_dictionary_pronunciation(monkeypatch):
    import syllabify_core.pronunciation as pronunciation

    monkeypatch.setattr(pronunciation.eng_to_ipa, "convert", lambda _: "*unlisted*")

    with pytest.raises(PronunciationNotFoundError):
        transcribe_word("syllabify")


def test_uses_maximal_legal_onset_for_intervocalic_clusters():
    result = transcribe_word("computer")

    assert result.syllabified_ipa == "kəm.ˈpju.tər"
    assert [syllable.cv_pattern for syllable in result.syllables] == [
        "CVC",
        "CCV",
        "CV",
    ]


def test_keeps_adjacent_vowels_in_one_nucleus_when_the_dictionary_does():
    result = transcribe_word("fire")

    assert len(result.syllables) == 1


def test_does_not_assign_the_ng_sound_to_an_onset():
    result = transcribe_word("singer")

    assert result.syllabified_ipa == "ˈsɪŋ.ər"
    assert [syllable.cv_pattern for syllable in result.syllables] == [
        "CVC",
        "V",
    ]


def test_splits_adjacent_vowels_when_the_second_has_stress():
    result = transcribe_word("algorithm")

    assert len(result.syllables) == 4
    assert result.syllabified_ipa.replace(".", "").replace("ˈ", "").replace(
        "ˌ", ""
    ) == result.ipa.replace("ˈ", "").replace("ˌ", "")


def test_preserves_stress_placement_from_the_dictionary():
    result = transcribe_word("quickly")

    assert result.syllabified_ipa.replace(".", "") == result.ipa


def test_generates_ranked_mop_alternatives():
    result = transcribe_word("beautiful")
    alternatives = syllabify_arpabet_alternatives(
        " ".join(result.arpabet_phonemes),
        result.ipa,
        limit=3,
    )

    assert len(alternatives) >= 2
    assert alternatives[0].probability >= alternatives[-1].probability
    assert round(sum(item.probability for item in alternatives), 6) == 1.0
    assert [
        tuple(syllable.arpabet_phonemes for syllable in item.syllables)
        for item in alternatives
    ] == [
        (
            ("b", "y", "uw1"),
            ("t", "ah0"),
            ("f", "ah0", "l"),
        ),
        (
            ("b", "y", "uw1"),
            ("t", "ah0", "f"),
            ("ah0", "l"),
        ),
        (
            ("b", "y", "uw1", "t"),
            ("ah0",),
            ("f", "ah0", "l"),
        ),
    ]


def test_crf_rescoring_returns_normalized_probabilities():
    result = transcribe_word("secret")

    assert len(result.alternatives) >= 2
    assert round(
        sum(alternative.probability for alternative in result.alternatives),
        6,
    ) == 1.0


def test_evaluates_crf_against_mop_without_training_on_held_out_words():
    evaluation = evaluate_builtin_corpus()

    assert evaluation.examples >= 20
    assert 0 <= evaluation.mop_exact_accuracy <= 1
    assert 0 <= evaluation.crf_exact_accuracy <= 1
    assert 0 <= evaluation.mop_boundary_f1 <= 1
    assert 0 <= evaluation.crf_boundary_f1 <= 1
