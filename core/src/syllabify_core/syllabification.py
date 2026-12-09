from dataclasses import dataclass
from itertools import product

import eng_to_ipa


_LEGAL_ONSETS = {
    ("B", "L"),
    ("B", "R"),
    ("B", "Y"),
    ("D", "R"),
    ("D", "W"),
    ("F", "L"),
    ("F", "R"),
    ("F", "Y"),
    ("G", "L"),
    ("G", "R"),
    ("G", "W"),
    ("G", "Y"),
    ("HH", "W"),
    ("HH", "Y"),
    ("K", "L"),
    ("K", "R"),
    ("K", "W"),
    ("K", "Y"),
    ("P", "L"),
    ("P", "R"),
    ("P", "Y"),
    ("S", "F"),
    ("S", "K"),
    ("S", "L"),
    ("S", "M"),
    ("S", "N"),
    ("S", "P"),
    ("S", "T"),
    ("S", "W"),
    ("S", "Y"),
    ("T", "R"),
    ("T", "W"),
    ("TH", "R"),
    ("S", "K", "L"),
    ("S", "K", "R"),
    ("S", "K", "W"),
    ("S", "P", "L"),
    ("S", "P", "R"),
    ("S", "T", "R"),
}


@dataclass(frozen=True, slots=True)
class Syllable:
    ipa: str
    cv_pattern: str
    arpabet_phonemes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SyllabificationAlternative:
    syllables: tuple[Syllable, ...]
    probability: float


def syllabify_arpabet(
    phonemes: str,
    pronunciation_ipa: str,
) -> tuple[Syllable, ...]:
    tokens = phonemes.split()
    bases = tuple(_phone_base(token) for token in tokens)
    phone_types = eng_to_ipa.phones
    try:
        is_vowel = tuple(phone_types[base] == "vowel" for base in bases)
    except KeyError as error:
        raise ValueError(f"Unknown ARPAbet phoneme: {error.args[0]}") from error

    nuclei: list[list[int]] = []
    for index, vowel in enumerate(is_vowel):
        if not vowel:
            continue

        if (
            index > 0
            and is_vowel[index - 1]
            and [bases[index - 1], bases[index]] not in eng_to_ipa.hiatus
            and tokens[index][-1:] not in {"1", "2"}
        ):
            nuclei[-1].append(index)
        else:
            nuclei.append([index])

    if not nuclei:
        raise ValueError("The pronunciation contains no syllable nucleus.")

    starts = [0]
    for left_nucleus, right_nucleus in zip(nuclei, nuclei[1:]):
        cluster_start = left_nucleus[-1] + 1
        cluster_end = right_nucleus[0]
        cluster = tuple(bases[cluster_start:cluster_end])
        onset_size = _maximal_legal_onset_size(cluster)
        starts.append(cluster_end - onset_size)

    phone_ipa = tuple(
        eng_to_ipa.cmu_to_ipa([[token]], stress_marking=None)[0][0]
        for token in tokens
    )
    plain_ipa = "".join(
        character
        for character in "".join(phone_ipa)
        if character not in {"ˈ", "ˌ"}
    )
    ipa_offsets = [0]
    for start in starts[1:]:
        phone_offset = sum(len(phone) for phone in phone_ipa[:start])
        ipa_offsets.append(
            _ipa_position_for_offset(pronunciation_ipa, phone_ipa, phone_offset)
        )

    syllables: list[Syllable] = []
    for syllable_index, start in enumerate(starts):
        end = starts[syllable_index + 1] if syllable_index + 1 < len(starts) else len(tokens)
        syllable_bases = bases[start:end]
        ipa_start = ipa_offsets[syllable_index]
        ipa_end = (
            ipa_offsets[syllable_index + 1]
            if syllable_index + 1 < len(ipa_offsets)
            else len(pronunciation_ipa)
        )
        pattern = "".join(
            "V" if phone_types[base] == "vowel" else "C"
            for base in syllable_bases
        )
        syllables.append(
            Syllable(
                ipa=pronunciation_ipa[ipa_start:ipa_end],
                cv_pattern=pattern,
                arpabet_phonemes=tuple(tokens[start:end]),
            )
        )

    ipa_without_stress = "".join(
        character
        for character in pronunciation_ipa
        if character not in {"ˈ", "ˌ"}
    )
    if plain_ipa != ipa_without_stress:
        raise ValueError("The ARPAbet phones do not match the IPA transcription.")

    return tuple(syllables)


def syllabify_arpabet_alternatives(
    phonemes: str,
    pronunciation_ipa: str,
    limit: int = 3,
) -> tuple[SyllabificationAlternative, ...]:
    if limit < 1:
        raise ValueError("The alternative limit must be positive.")

    primary = syllabify_arpabet(phonemes, pronunciation_ipa)
    if len(primary) == 1:
        return (
            SyllabificationAlternative(
                syllables=primary,
                probability=1.0,
            ),
        )

    tokens = phonemes.split()
    bases = tuple(_phone_base(token) for token in tokens)
    phone_types = eng_to_ipa.phones
    is_vowel = tuple(phone_types[_phone_base(token)] == "vowel" for token in tokens)

    nuclei: list[list[int]] = []
    for index, vowel in enumerate(is_vowel):
        if not vowel:
            continue
        if (
            index > 0
            and is_vowel[index - 1]
            and [bases[index - 1], bases[index]] not in eng_to_ipa.hiatus
            and tokens[index][-1:] not in {"1", "2"}
        ):
            nuclei[-1].append(index)
        else:
            nuclei.append([index])

    boundary_options: list[list[int]] = []
    for left_nucleus, right_nucleus in zip(nuclei, nuclei[1:]):
        cluster_start = left_nucleus[-1] + 1
        cluster_end = right_nucleus[0]
        cluster = tuple(bases[cluster_start:cluster_end])
        if not cluster:
            boundary_options.append([cluster_end])
            continue

        options = [
            cluster_end - onset_size
            for onset_size in range(0, min(3, len(cluster)) + 1)
            if onset_size == 0
            or _is_legal_onset(tuple(phone.upper() for phone in cluster[-onset_size:]))
        ]
        boundary_options.append(sorted(set(options)))

    if not boundary_options:
        return (
            SyllabificationAlternative(
                syllables=primary,
                probability=1.0,
            ),
        )

    candidates: dict[tuple[int, ...], float] = {}
    for starts_suffix in product(*boundary_options):
        starts = (0,) + starts_suffix
        score = 0.0
        for index, start in enumerate(starts_suffix, start=1):
            cluster_start = nuclei[index - 1][-1] + 1
            cluster = tuple(bases[cluster_start:nuclei[index][0]])
            if not cluster:
                continue
            maximal_start = (
                nuclei[index][0]
                - _maximal_legal_onset_size(cluster)
            )
            score += 1.0 if start == maximal_start else 0.25
        candidates[starts] = score

    ranked = sorted(
        candidates.items(),
        key=lambda item: (-item[1], item[0]),
    )
    ranked = ranked[:limit]
    total_score = sum(score for _, score in ranked)
    if total_score == 0:
        total_score = float(len(ranked))

    alternatives: list[SyllabificationAlternative] = []
    for starts, score in ranked:
        syllables = _build_syllables_from_starts(
            bases,
            phone_types,
            tokens,
            pronunciation_ipa,
            starts,
        )
        alternatives.append(
            SyllabificationAlternative(
                syllables=syllables,
                probability=round(score / total_score, 6),
            )
        )

    if not alternatives:
        return (
            SyllabificationAlternative(
                syllables=primary,
                probability=1.0,
            ),
        )

    probabilities = [alternative.probability for alternative in alternatives]
    probability_sum = sum(probabilities)
    if probability_sum != 1.0:
        alternatives[-1] = SyllabificationAlternative(
            syllables=alternatives[-1].syllables,
            probability=round(
                alternatives[-1].probability + (1.0 - probability_sum),
                6,
            ),
        )
    return tuple(alternatives)


def _build_syllables_from_starts(
    bases: tuple[str, ...],
    phone_types: dict[str, str],
    tokens: tuple[str, ...],
    pronunciation_ipa: str,
    starts: tuple[int, ...],
) -> tuple[Syllable, ...]:
    phone_ipa = tuple(
        eng_to_ipa.cmu_to_ipa([[token]], stress_marking=None)[0][0]
        for token in tokens
    )
    ipa_offsets = [0]
    for start in starts[1:]:
        phone_offset = sum(len(phone) for phone in phone_ipa[:start])
        ipa_offsets.append(
            _ipa_position_for_offset(pronunciation_ipa, phone_ipa, phone_offset)
        )

    syllables: list[Syllable] = []
    for syllable_index, start in enumerate(starts):
        end = (
            starts[syllable_index + 1]
            if syllable_index + 1 < len(starts)
            else len(tokens)
        )
        ipa_start = ipa_offsets[syllable_index]
        ipa_end = (
            ipa_offsets[syllable_index + 1]
            if syllable_index + 1 < len(ipa_offsets)
            else len(pronunciation_ipa)
        )
        pattern = "".join(
            "V" if phone_types[base] == "vowel" else "C"
            for base in bases[start:end]
        )
        syllables.append(
            Syllable(
                ipa=pronunciation_ipa[ipa_start:ipa_end],
                cv_pattern=pattern,
                arpabet_phonemes=tuple(tokens[start:end]),
            )
        )
    return tuple(syllables)


def _phone_base(token: str) -> str:
    return token[:-1].lower() if token[-1:] in {"0", "1", "2"} else token.lower()


def _is_legal_onset(onset: tuple[str, ...]) -> bool:
    return (
        len(onset) == 1
        and onset[0] != "NG"
    ) or onset in _LEGAL_ONSETS


def _maximal_legal_onset_size(cluster: tuple[str, ...]) -> int:
    for onset_size in range(min(3, len(cluster)), 0, -1):
        onset = tuple(phone.upper() for phone in cluster[-onset_size:])
        if (onset_size == 1 and onset[0] != "NG") or onset in _LEGAL_ONSETS:
            return onset_size
    return 0


def _ipa_position_for_offset(
    pronunciation: str,
    phone_ipa: tuple[str, ...],
    phone_offset: int,
) -> int:
    plain_length = sum(len(phone) for phone in phone_ipa)
    if phone_offset == plain_length:
        return len(pronunciation)

    plain_offset = 0
    for index, character in enumerate(pronunciation):
        if plain_offset == phone_offset:
            return index
        if character not in {"ˈ", "ˌ"}:
            plain_offset += 1

    raise ValueError("Could not locate a syllable boundary in the IPA transcription.")
