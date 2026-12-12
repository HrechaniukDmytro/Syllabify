import pytest

from syllabify_core import (
    EspeakPhonemizationError,
    InvalidWordError,
    MAX_WORDS_PER_ANALYSIS,
    PatternStatistics,
    analyze_words,
)
import syllabify_core.speech as speech


def test_reports_syllable_sequence_frequencies_and_intervals():
    report = analyze_words(["beautiful", "computer"])

    assert report.syllable_sequence == (
        "CCV",
        "CV",
        "CVC",
        "CVC",
        "CCV",
        "CV",
    )
    assert report.total_syllables == 6
    assert report.frequencies == (
        PatternStatistics(
            pattern="CCV",
            count=2,
            positions=(1, 5),
            intervals=(4,),
        ),
        PatternStatistics(
            pattern="CV",
            count=2,
            positions=(2, 6),
            intervals=(4,),
        ),
        PatternStatistics(
            pattern="CVC",
            count=2,
            positions=(3, 4),
            intervals=(1,),
        ),
    )


def test_rejects_an_empty_word_list():
    with pytest.raises(ValueError, match="at least one word"):
        analyze_words([])


def test_rejects_more_than_the_supported_number_of_words():
    with pytest.raises(ValueError, match="at most 50 words"):
        analyze_words(["beautiful"] * (MAX_WORDS_PER_ANALYSIS + 1))


def test_invalid_or_unprocessable_words_fail_the_whole_report(monkeypatch):
    with pytest.raises(InvalidWordError):
        analyze_words(["beautiful", "two words"])

    def fail_to_phonemize(_word):
        raise EspeakPhonemizationError("Unsupported phoneme.")

    monkeypatch.setattr(speech, "phonemize_english_word", fail_to_phonemize)
    with pytest.raises(EspeakPhonemizationError, match="Unsupported phoneme"):
        analyze_words(["beautiful", "qzxqzx"])
