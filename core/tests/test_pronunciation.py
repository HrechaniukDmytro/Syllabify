import pytest

from syllabify_core import (
    InvalidWordError,
    PronunciationNotFoundError,
    transcribe_word,
)


def test_transcribes_a_known_word():
    result = transcribe_word("beautiful")

    assert result.word == "beautiful"
    assert result.ipa
    assert "*" not in result.ipa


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
