import pytest

from syllabify_core import (
    CorpusFormatError,
    EspeakPhonemizationError,
    InvalidWordError,
    evaluate_builtin_corpus,
    evaluate_labeled_corpus,
    load_labeled_corpus,
    syllabify_arpabet_alternatives,
    transcribe_word,
)
import syllabify_core.speech as speech


def test_transcribes_a_known_word():
    result = transcribe_word("beautiful")

    assert result.pronunciation_source == "dictionary"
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


def test_uses_g2p_fallback_for_words_missing_from_the_dictionary(monkeypatch):
    monkeypatch.setattr(
        speech,
        "phonemize_english_word",
        lambda _: (
            "ih0",
            "n",
            "s",
            "ah0",
            "f",
            "ih1",
            "sh",
            "ah0",
            "n",
            "s",
            "iy0",
        ),
    )

    result = transcribe_word("insufficiency")

    assert result.pronunciation_source == "g2p"
    assert result.ipa == "ɪnsəˈfɪʃənsi"
    assert result.arpabet_phonemes == (
        "ih0",
        "n",
        "s",
        "ah0",
        "f",
        "ih1",
        "sh",
        "ah0",
        "n",
        "s",
        "iy0",
    )


def test_reports_when_g2p_cannot_parse_espeak_output(monkeypatch):
    monkeypatch.setattr(
        speech,
        "phonemize_english_word",
        lambda _: (_ for _ in ()).throw(
            EspeakPhonemizationError("Unsupported phoneme.")
        ),
    )

    with pytest.raises(EspeakPhonemizationError, match="Unsupported phoneme"):
        transcribe_word("insufficiency")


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
    assert evaluation.reference_boundaries > 0
    assert evaluation.reference_syllables > evaluation.examples
    assert evaluation.mop_exact_accuracy == 1
    assert evaluation.mop_boundary_precision == 1
    assert evaluation.mop_boundary_recall == 1
    assert evaluation.mop_boundary_f1 == 1
    assert evaluation.mop_syllable_precision == 1
    assert evaluation.mop_syllable_recall == 1
    assert evaluation.mop_syllable_f1 == 1
    assert 0 <= evaluation.mop_exact_accuracy <= 1
    assert 0 <= evaluation.crf_exact_accuracy <= 1
    assert 0 <= evaluation.crf_mrr <= 1
    for metric in (
        evaluation.mop_boundary_precision,
        evaluation.mop_boundary_recall,
        evaluation.mop_boundary_f1,
        evaluation.crf_boundary_precision,
        evaluation.crf_boundary_recall,
        evaluation.crf_boundary_f1,
        evaluation.mop_syllable_precision,
        evaluation.mop_syllable_recall,
        evaluation.mop_syllable_f1,
        evaluation.crf_syllable_precision,
        evaluation.crf_syllable_recall,
        evaluation.crf_syllable_f1,
    ):
        assert 0 <= metric <= 1
    assert all(
        error.reference_syllables != error.predicted_syllables
        for error in evaluation.crf_errors
    )


def test_loads_external_arpabet_corpus_and_checks_it_against_cmudict(tmp_path):
    corpus_path = tmp_path / "syllables.csv"
    corpus_path.write_text(
        "word,arpabet_syllables\n"
        "beautiful,\"B Y UW1 | T AH0 | F AH0 L\"\n"
        "secret,\"S IY1 | K R IH0 T\"\n",
        encoding="utf-8",
    )

    examples = load_labeled_corpus(corpus_path)

    assert [example[0] for example in examples] == ["beautiful", "secret"]
    assert len(examples[0][1]) == len(examples[0][3])
    assert evaluate_labeled_corpus(examples).examples == 2


def test_configured_corpus_is_used_for_crf_training(monkeypatch, tmp_path):
    import syllabify_core.crf_model as crf_model

    corpus_path = tmp_path / "syllables.csv"
    corpus_path.write_text(
        "word,arpabet_syllables\n"
        "beautiful,\"B Y UW1 | T AH0 | F AH0 L\"\n"
        "secret,\"S IY1 | K R IH0 T\"\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("SYLLABIFY_CRF_CORPUS", str(corpus_path))

    examples = crf_model._configured_training_examples()

    assert [example[0] for example in examples] == ["beautiful", "secret"]


def test_validates_configured_corpus_even_without_alternatives(
    monkeypatch, tmp_path
):
    import syllabify_core.crf_model as crf_model

    monkeypatch.setattr(crf_model, "_CRF_TAGGER", None)
    monkeypatch.setenv(
        "SYLLABIFY_CRF_CORPUS",
        str(tmp_path / "missing.csv"),
    )

    with pytest.raises(CorpusFormatError, match="Could not read corpus file"):
        transcribe_word("fire")


def test_missing_external_corpus_reports_a_format_error(tmp_path):
    with pytest.raises(CorpusFormatError, match="Could not read corpus file"):
        load_labeled_corpus(tmp_path / "missing.csv")


@pytest.mark.parametrize(
    ("csv_content", "error"),
    [
        (
            "word,arpabet_syllables\nbeautiful,\"B Y UW1 | T AH0 | F AH0 L\"\n",
            "at least two",
        ),
        (
            "word,arpabet_syllables\nbeautiful,\"B Y UW1 | T AH0 | Q AH0\"\nsecret,\"S IY1 | K R IH0 T\"\n",
            "unknown ARPAbet phone",
        ),
        (
            "word,arpabet_syllables\nbeautiful,\"B Y UW1 | T AH0 | F AH0 L\"\nbeautiful,\"B Y UW1 | T AH0 | F AH0 L\"\n",
            "duplicate word",
        ),
        (
            "word,arpabet_syllables\nbeautiful,\"B Y UW1 | T AH0\"\nsecret,\"S IY1 | K R IH0 T\"\n",
            "do not match",
        ),
    ],
)
def test_rejects_invalid_external_corpus(csv_content, error, tmp_path):
    corpus_path = tmp_path / "invalid.csv"
    corpus_path.write_text(csv_content, encoding="utf-8")

    with pytest.raises(CorpusFormatError, match=error):
        load_labeled_corpus(corpus_path)
