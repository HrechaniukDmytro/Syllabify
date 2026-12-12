import subprocess

import pytest

from syllabify_core import (
    CorpusFormatError,
    EspeakPhonemizationError,
    InvalidWordError,
    evaluate_labeled_corpus,
    load_builtin_corpus,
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


def test_transcribes_hrechaniuk_with_espeak_palatalization_marker(monkeypatch):
    monkeypatch.setenv("ESPEAK_NG_PATH", "espeak-ng")
    monkeypatch.setattr(speech.shutil, "which", lambda _: "espeak-ng")
    monkeypatch.setattr(
        speech.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command,
            0,
            stdout=b"h|r|E|tS|'eI|n|I2|;|,V|k\r\n",
            stderr=b"",
        ),
    )

    result = transcribe_word("hrechaniuk")

    assert result.pronunciation_source == "g2p"
    assert len(result.syllables) > 1
    assert "." in result.syllabified_ipa


@pytest.mark.parametrize(
    ("word", "espeak_stdout"),
    [
        ("hrechaniuk", b"h|r|E|tS|'eI|n|I2|;|,V|k\r\n"),
        ("cybersecurity", b"s|,aI|b|3|s|I#|k|j|'U@|r|I#|t#|i\r\n"),
        ("syllabifier", b"s|'I|l|a#|b|,I|f|aI3\r\n"),
        ("schwarzenegger", b"S|w|'O@|z|@|n|,E|g|3\r\n"),
        ("entrepreneurship", b",0|n|t|r|I2|p|r|@|n|'U@|S|I|p\r\n"),
        ("queueing", b"k|j|'u:|I2|N\r\n"),
        ("pure", b"p|j|'U@\r\n"),
        ("tour", b"t|'U@\r\n"),
        ("care", b"k|'e@\r\n"),
    ],
)
def test_oov_words_get_arpabet_and_syllables_via_g2p(
    monkeypatch, word, espeak_stdout
):
    import eng_to_ipa

    monkeypatch.setenv("ESPEAK_NG_PATH", "espeak-ng")
    monkeypatch.setattr(speech.shutil, "which", lambda _: "espeak-ng")
    monkeypatch.setattr(eng_to_ipa, "convert", lambda _word: f"*{_word}*")
    monkeypatch.setattr(
        speech.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command,
            0,
            stdout=espeak_stdout,
            stderr=b"",
        ),
    )

    result = transcribe_word(word)

    assert result.pronunciation_source == "g2p"
    assert result.arpabet_phonemes
    assert result.ipa
    assert "*" not in result.ipa
    assert len(result.syllables) >= 1
    assert "".join(syllable.ipa for syllable in result.syllables) == result.ipa


@pytest.mark.parametrize("voice", ["en-us", "en-gb"])
@pytest.mark.parametrize(
    "word",
    [
        "hrechaniuk",
        "cybersecurity",
        "syllabifier",
        "schwarzenegger",
        "entrepreneurship",
        "queueing",
        "pure",
        "tour",
        "care",
    ],
)
def test_oov_words_transcribe_with_live_espeak_when_available(
    monkeypatch, word, voice
):
    import shutil
    import eng_to_ipa

    if shutil.which("espeak-ng") is None:
        pytest.skip("espeak-ng is not installed in this environment.")

    monkeypatch.setattr(eng_to_ipa, "convert", lambda _word: f"*{_word}*")

    result = transcribe_word(word, espeak_voice=voice)

    assert result.pronunciation_source == "g2p"
    assert result.arpabet_phonemes
    assert result.ipa
    assert "*" not in result.ipa
    assert len(result.syllables) >= 1
    assert "".join(syllable.ipa for syllable in result.syllables) == result.ipa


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


def test_loads_500_unique_syllabified_cmu_examples():
    examples = load_builtin_corpus()

    assert len(examples) == 500
    assert len({example[0] for example in examples}) == 500
    assert all(len(example[1]) == len(example[3]) for example in examples)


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
    evaluation = evaluate_labeled_corpus(examples)
    assert evaluation.examples == 2
    assert evaluation.reference_boundaries == 3
    assert 0 <= evaluation.crf_exact_accuracy <= 1
    assert 0 <= evaluation.crf_mrr <= 1
    assert 0 <= evaluation.crf_boundary_precision <= 1
    assert 0 <= evaluation.crf_boundary_recall <= 1
    assert 0 <= evaluation.crf_boundary_f1 <= 1
    assert 0 <= evaluation.crf_syllable_precision <= 1
    assert 0 <= evaluation.crf_syllable_recall <= 1
    assert 0 <= evaluation.crf_syllable_f1 <= 1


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
