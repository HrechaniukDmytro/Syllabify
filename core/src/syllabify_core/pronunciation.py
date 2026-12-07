import re
from dataclasses import dataclass

import eng_to_ipa


class InvalidWordError(ValueError):
    """Raised when the input is not a single English alphabetic word."""


class PronunciationNotFoundError(LookupError):
    """Raised when no pronunciation is available for a valid word."""


@dataclass(frozen=True, slots=True)
class Pronunciation:
    word: str
    ipa: str


def transcribe_word(word: str) -> Pronunciation:
    normalized_word = word.strip().lower() if isinstance(word, str) else ""
    if not re.fullmatch(r"[a-z]+", normalized_word):
        raise InvalidWordError("Enter one English word using letters A-Z.")

    ipa = eng_to_ipa.convert(normalized_word)
    if not ipa or "*" in ipa:
        raise PronunciationNotFoundError(
            f"No pronunciation was found for '{normalized_word}'."
        )

    return Pronunciation(word=normalized_word, ipa=ipa)
