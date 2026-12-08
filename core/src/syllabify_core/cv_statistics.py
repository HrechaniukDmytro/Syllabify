from collections.abc import Sequence
from dataclasses import dataclass

from syllabify_core.pronunciation import (
    Pronunciation,
    transcribe_word,
)


MAX_WORDS_PER_ANALYSIS = 50


@dataclass(frozen=True, slots=True)
class PatternStatistics:
    pattern: str
    count: int
    positions: tuple[int, ...]
    intervals: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class CVStatisticsReport:
    words: tuple[Pronunciation, ...]
    syllable_sequence: tuple[str, ...]
    frequencies: tuple[PatternStatistics, ...]

    @property
    def total_syllables(self) -> int:
        return len(self.syllable_sequence)


def analyze_words(words: Sequence[str]) -> CVStatisticsReport:
    if not words:
        raise ValueError("Provide at least one word to analyze.")
    if len(words) > MAX_WORDS_PER_ANALYSIS:
        raise ValueError(
            f"A single analysis can contain at most {MAX_WORDS_PER_ANALYSIS} words."
        )

    pronunciations = tuple(transcribe_word(word) for word in words)
    syllable_sequence = tuple(
        syllable.cv_pattern
        for pronunciation in pronunciations
        for syllable in pronunciation.syllables
    )

    positions_by_pattern: dict[str, list[int]] = {}
    for position, pattern in enumerate(syllable_sequence, start=1):
        positions_by_pattern.setdefault(pattern, []).append(position)

    frequencies = tuple(
        PatternStatistics(
            pattern=pattern,
            count=len(positions),
            positions=tuple(positions),
            intervals=tuple(
                later - earlier
                for earlier, later in zip(positions, positions[1:])
            ),
        )
        for pattern, positions in positions_by_pattern.items()
    )

    return CVStatisticsReport(
        words=pronunciations,
        syllable_sequence=syllable_sequence,
        frequencies=frequencies,
    )
