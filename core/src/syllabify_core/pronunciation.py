import re
from dataclasses import dataclass
from typing import Literal

import eng_to_ipa

from syllabify_core.crf_model import rescore_syllabification_alternatives
from syllabify_core.syllabification import (
    SyllabificationAlternative,
    Syllable,
    syllabify_arpabet,
    syllabify_arpabet_alternatives,
)


class InvalidWordError(ValueError):
    """Raised when the input is not a single English alphabetic word."""


class PronunciationNotFoundError(LookupError):
    """Raised when no pronunciation is available for a valid word."""

    def __init__(self, word: str) -> None:
        self.word = word
        super().__init__(f"No pronunciation was found for '{word}'.")


@dataclass(frozen=True, slots=True)
class Pronunciation:
    word: str
    ipa: str
    syllables: tuple[Syllable, ...]
    arpabet_phonemes: tuple[str, ...]
    alternatives: tuple[SyllabificationAlternative, ...]
    pronunciation_source: Literal["dictionary", "g2p"]

    @property
    def syllabified_ipa(self) -> str:
        return ".".join(syllable.ipa for syllable in self.syllables)


def transcribe_word(
    word: str,
    *,
    espeak_voice: Literal["en-us", "en-gb"] = "en-us",
) -> Pronunciation:
    normalized_word = word.strip().lower() if isinstance(word, str) else ""
    if not re.fullmatch(r"[a-z]+", normalized_word):
        raise InvalidWordError("Enter one English word using letters A-Z.")

    ipa = eng_to_ipa.convert(normalized_word)
    if ipa and "*" not in ipa:
        pronunciations = eng_to_ipa.get_cmu([normalized_word])[0]
        selected_phonemes = next(
            (
                phonemes
                for phonemes in pronunciations
                if eng_to_ipa.cmu_to_ipa([[phonemes]])[0][0] == ipa
            ),
            None,
        )
        if selected_phonemes is None:
            raise RuntimeError(
                f"Could not match the pronunciation dictionary entry for "
                f"'{normalized_word}' to its IPA transcription."
            )
        arpabet_phonemes = tuple(selected_phonemes.split())
        pronunciation_source: Literal["dictionary", "g2p"] = "dictionary"
    else:
        from syllabify_core.speech import phonemize_english_word

        arpabet_phonemes = (
            phonemize_english_word(normalized_word)
            if espeak_voice == "en-us"
            else phonemize_english_word(normalized_word, voice=espeak_voice)
        )
        selected_phonemes = " ".join(arpabet_phonemes)
        ipa = eng_to_ipa.cmu_to_ipa([[selected_phonemes]])[0][0]
        pronunciation_source = "g2p"

    syllables = syllabify_arpabet(selected_phonemes, ipa)
    alternatives = syllabify_arpabet_alternatives(
        selected_phonemes,
        ipa,
        limit=3,
    )
    alternatives = rescore_syllabification_alternatives(
        arpabet_phonemes,
        alternatives,
    )

    if "".join(syllable.ipa for syllable in syllables) != ipa:
        raise RuntimeError(
            f"Could not align syllables with the IPA transcription for "
            f"'{normalized_word}'."
        )

    return Pronunciation(
        word=normalized_word,
        ipa=ipa,
        syllables=syllables,
        arpabet_phonemes=arpabet_phonemes,
        alternatives=alternatives,
        pronunciation_source=pronunciation_source,
    )
