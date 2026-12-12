import csv
import math
import os
import re
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TypeAlias

import pycrfsuite

from syllabify_core.syllabification import (
    SyllabificationAlternative,
    syllabify_arpabet,
    syllabify_arpabet_alternatives,
)


BUILTIN_SYLLABLE_CORPUS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("eye", ("ay1",)),
    ("beautiful", ("b y uw1", "t ah0", "f ah0 l")),
    ("computer", ("k ah0 m", "p y uw1", "t er0")),
    ("family", ("f ae1", "m ah0", "l iy0")),
    ("secret", ("s iy1", "k r ih0 t")),
    ("wonderful", ("w ah1 n", "d er0", "f ah0 l")),
    ("people", ("p iy1", "p ah0 l")),
    ("little", ("l ih1", "t ah0 l")),
    ("water", ("w ao1", "t er0")),
    ("paper", ("p ey1", "p er0")),
    ("music", ("m y uw1", "z ih0 k")),
    ("city", ("s ih1", "t iy0")),
    ("happy", ("h ae1", "p iy0")),
    ("orange", ("ao1", "r ih0 n d zh")),
    ("student", ("s t uw1", "d ah0 n t")),
    ("window", ("w ih1 n", "d ow0")),
    ("morning", ("m ao1 r", "n ih0 ng")),
    ("evening", ("iy1 v", "n ih0 ng")),
    ("answer", ("ae1 n", "s er0")),
    ("garden", ("g aa1 r", "d ah0 n")),
    ("yellow", ("y eh1", "l ow0")),
    ("purple", ("p er1", "p ah0 l")),
    ("simple", ("s ih1 m", "p ah0 l")),
    ("table", ("t ey1", "b ah0 l")),
    ("market", ("m aa1 r", "k ih0 t")),
)

_SONORITY = {
    "p": 1,
    "t": 1,
    "k": 1,
    "b": 2,
    "d": 2,
    "g": 2,
    "ch": 1,
    "jh": 2,
    "f": 3,
    "th": 3,
    "s": 3,
    "sh": 3,
    "hh": 3,
    "v": 4,
    "dh": 4,
    "z": 4,
    "zh": 4,
    "m": 5,
    "n": 5,
    "ng": 5,
    "l": 6,
    "r": 6,
    "y": 7,
    "w": 7,
}

_VOWELS = {
    "aa",
    "ae",
    "ah",
    "ao",
    "aw",
    "ay",
    "eh",
    "er",
    "ey",
    "ih",
    "iy",
    "ow",
    "oy",
    "uh",
    "uw",
}

_CRF_TAGGER: pycrfsuite.Tagger | None = None
TrainingExample: TypeAlias = tuple[
    str,
    tuple[str, ...],
    list[dict[str, str | int]],
    list[str],
]


class CorpusFormatError(ValueError):
    """Raised when a labeled syllabification corpus is invalid."""


@dataclass(frozen=True, slots=True)
class SyllabificationError:
    word: str
    reference_syllables: tuple[str, ...]
    predicted_syllables: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SyllabificationEvaluation:
    examples: int
    reference_boundaries: int
    reference_syllables: int
    mop_exact_accuracy: float
    crf_exact_accuracy: float
    mop_boundary_precision: float
    mop_boundary_recall: float
    mop_boundary_f1: float
    crf_boundary_precision: float
    crf_boundary_recall: float
    crf_boundary_f1: float
    mop_syllable_precision: float
    mop_syllable_recall: float
    mop_syllable_f1: float
    crf_syllable_precision: float
    crf_syllable_recall: float
    crf_syllable_f1: float
    crf_mrr: float
    crf_errors: tuple[SyllabificationError, ...]


def _phone_base(token: str) -> str:
    return token[:-1].lower() if token[-1:] in {"0", "1", "2"} else token.lower()


def _features(phonemes: tuple[str, ...], index: int) -> dict[str, str | int]:
    token = phonemes[index]
    base = _phone_base(token)
    stress = token[-1] if token[-1:] in {"0", "1", "2"} else "none"
    phone_class = "V" if base in _VOWELS else "C"
    features: dict[str, str | int] = {
        "bias": 1,
        "phone": base,
        "phone_class": phone_class,
        "stress": stress,
        "sonority": _SONORITY.get(base, 8 if base in _VOWELS else 0),
    }

    for offset in (-2, -1, 1, 2):
        neighbor_index = index + offset
        if 0 <= neighbor_index < len(phonemes):
            neighbor = _phone_base(phonemes[neighbor_index])
            features[f"offset:{offset}:phone"] = neighbor
            features[f"offset:{offset}:class"] = (
                "V" if neighbor in _VOWELS else "C"
            )
        else:
            features[f"offset:{offset}:boundary"] = "BOS" if offset < 0 else "EOS"

    return features


def _feature_sequence(phonemes: tuple[str, ...]) -> list[dict[str, str | int]]:
    return [_features(phonemes, index) for index in range(len(phonemes))]


def _labels_for_syllables(
    phonemes: tuple[str, ...],
    syllable_lengths: tuple[int, ...],
) -> list[str]:
    if sum(syllable_lengths) != len(phonemes):
        raise ValueError("Syllable lengths do not match the phoneme sequence.")

    labels: list[str] = []
    for length in syllable_lengths:
        if length == 1:
            labels.extend(("S",))
        elif length > 1:
            labels.append("B")
            labels.extend("I" for _ in range(length - 2))
            labels.append("E")
        else:
            raise ValueError("A syllable must contain at least one phoneme.")
    return labels


def _load_training_examples() -> list[
    TrainingExample
]:
    import eng_to_ipa

    examples = []

    for word, syllable_phonemes in BUILTIN_SYLLABLE_CORPUS:
        pronunciations = eng_to_ipa.get_cmu([word])
        if not pronunciations:
            continue

        selected = next(
            (
                pronunciation
                for pronunciation in pronunciations[0]
                if tuple(pronunciation.split()) == tuple(
                    phone
                    for group in syllable_phonemes
                    for phone in group.split()
                )
            ),
            None,
        )
        if selected is None:
            continue

        flat_phonemes = tuple(selected.split())
        lengths = tuple(len(group.split()) for group in syllable_phonemes)
        examples.append(
            (
                word,
                flat_phonemes,
                _feature_sequence(flat_phonemes),
                _labels_for_syllables(flat_phonemes, lengths),
            )
        )

    return examples


def _configured_training_examples() -> list[TrainingExample]:
    corpus_path = os.environ.get("SYLLABIFY_CRF_CORPUS")
    if corpus_path:
        return load_labeled_corpus(corpus_path)
    return _load_training_examples()


def _fit_tagger(
    examples: list[TrainingExample],
) -> pycrfsuite.Tagger:
    trainer = pycrfsuite.Trainer(algorithm="lbfgs", verbose=False)
    trainer.set("c1", "0.1")
    trainer.set("c2", "0.1")
    trainer.set("max_iterations", "50")
    trainer.set("feature.possible_transitions", "1")

    for _, _, features, labels in examples:
        trainer.append(features, labels)

    with tempfile.TemporaryDirectory() as temporary_directory:
        model_path = Path(temporary_directory) / "syllabification.crfsuite"
        trainer.train(str(model_path))
        tagger = pycrfsuite.Tagger()
        tagger.open(str(model_path))
        return tagger


def _train_tagger() -> pycrfsuite.Tagger | None:
    global _CRF_TAGGER

    if _CRF_TAGGER is not None:
        return _CRF_TAGGER

    examples = _configured_training_examples()
    if not examples:
        return None

    _CRF_TAGGER = _fit_tagger(examples)
    return _CRF_TAGGER


def rescore_syllabification_alternatives(
    phonemes: tuple[str, ...],
    alternatives: tuple[SyllabificationAlternative, ...],
) -> tuple[SyllabificationAlternative, ...]:
    if len(alternatives) < 2 and not os.environ.get("SYLLABIFY_CRF_CORPUS"):
        return alternatives

    tagger = _train_tagger()
    if tagger is None or len(alternatives) < 2:
        return alternatives

    features = _feature_sequence(phonemes)
    tagger.tag(features)
    scores: list[float] = []
    for alternative in alternatives:
        lengths = tuple(
            len(syllable.arpabet_phonemes)
            for syllable in alternative.syllables
        )
        try:
            labels = _labels_for_syllables(phonemes, lengths)
        except ValueError:
            continue

        score = math.log(max(tagger.probability(labels), 1e-12))
        scores.append(score)

    if len(scores) != len(alternatives):
        return alternatives

    maximum = max(scores)
    weights = [math.exp(score - maximum) for score in scores]
    total = sum(weights)
    if total == 0:
        return alternatives

    probabilities = [round(weight / total, 6) for weight in weights]
    probability_sum = sum(probabilities)
    probabilities[-1] = round(probabilities[-1] + (1.0 - probability_sum), 6)

    return tuple(
        replace(alternative, probability=probability)
        for alternative, probability in zip(alternatives, probabilities)
    )


def _boundary_positions(labels: list[str] | tuple[str, ...]) -> set[int]:
    return {
        index + 1
        for index, label in enumerate(labels[:-1])
        if label in {"E", "S"}
    }


def _precision_recall_f1(
    predicted: set[tuple[int, ...]],
    expected: set[tuple[int, ...]],
) -> tuple[float, float, float]:
    true_positives = len(predicted & expected)
    precision = (
        true_positives / len(predicted)
        if predicted
        else float(not expected)
    )
    recall = (
        true_positives / len(expected)
        if expected
        else float(not predicted)
    )
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return precision, recall, f1


def evaluate_builtin_corpus() -> SyllabificationEvaluation:
    return evaluate_labeled_corpus(load_builtin_corpus())


def load_builtin_corpus() -> list[TrainingExample]:
    return _load_training_examples()


def export_labeled_corpus(
    examples: list[TrainingExample],
    path: str | Path,
) -> None:
    with Path(path).open("w", encoding="utf-8", newline="") as corpus_file:
        writer = csv.DictWriter(
            corpus_file,
            fieldnames=("word", "arpabet_syllables"),
        )
        writer.writeheader()
        for word, phonemes, _, labels in examples:
            syllables = _syllables_from_labels(phonemes, labels)
            writer.writerow(
                {
                    "word": word,
                    "arpabet_syllables": " | ".join(syllables),
                }
            )


def load_labeled_corpus(path: str | Path) -> list[TrainingExample]:
    import eng_to_ipa

    corpus_path = Path(path)
    examples: list[TrainingExample] = []
    seen_words: set[str] = set()

    try:
        with corpus_path.open("r", encoding="utf-8-sig", newline="") as corpus_file:
            reader = csv.DictReader(corpus_file)
            if reader.fieldnames is None or not {
                "word",
                "arpabet_syllables",
            }.issubset(reader.fieldnames):
                raise CorpusFormatError(
                    "CSV must have 'word' and 'arpabet_syllables' columns."
                )

            for line_number, row in enumerate(reader, start=2):
                word = (row.get("word") or "").strip().lower()
                syllable_text = row.get("arpabet_syllables") or ""
                if not re.fullmatch(r"[a-z]+", word):
                    raise CorpusFormatError(
                        f"Line {line_number}: word must contain only A-Z letters."
                    )
                if word in seen_words:
                    raise CorpusFormatError(
                        f"Line {line_number}: duplicate word {word!r}."
                    )

                groups = tuple(
                    tuple(phone.lower() for phone in group.split())
                    for group in syllable_text.split("|")
                )
                if not groups or any(not group for group in groups):
                    raise CorpusFormatError(
                        f"Line {line_number}: provide non-empty syllables "
                        "separated by '|'."
                    )

                phonemes = tuple(phone for group in groups for phone in group)
                try:
                    for phone in phonemes:
                        phone_base = _phone_base(phone)
                        if phone_base not in eng_to_ipa.phones:
                            raise CorpusFormatError(
                                f"Line {line_number}: unknown ARPAbet phone "
                                f"{phone!r}."
                            )
                except KeyError as error:
                    raise CorpusFormatError(
                        f"Line {line_number}: unknown ARPAbet phone "
                        f"{error.args[0]!r}."
                    ) from error

                pronunciations = eng_to_ipa.get_cmu([word])
                if not pronunciations or not any(
                    tuple(pronunciation.split()) == phonemes
                    for pronunciation in pronunciations[0]
                ):
                    raise CorpusFormatError(
                        f"Line {line_number}: ARPAbet phones do not match "
                        f"a CMU pronunciation for {word!r}."
                    )

                lengths = tuple(len(group) for group in groups)
                examples.append(
                    (
                        word,
                        phonemes,
                        _feature_sequence(phonemes),
                        _labels_for_syllables(phonemes, lengths),
                    )
                )
                seen_words.add(word)
    except OSError as error:
        raise CorpusFormatError(
            f"Could not read corpus file {corpus_path}: {error}"
        ) from error
    except csv.Error as error:
        raise CorpusFormatError(
            f"Could not parse corpus file {corpus_path}: {error}"
        ) from error

    if len(examples) < 2:
        raise CorpusFormatError(
            "The corpus must contain at least two valid labeled words."
        )
    return examples


def evaluate_labeled_corpus(
    examples: list[TrainingExample],
) -> SyllabificationEvaluation:
    import eng_to_ipa

    if len(examples) < 2:
        raise RuntimeError("At least two labeled examples are required to evaluate.")

    mop_correct = 0
    crf_correct = 0
    crf_reciprocal_rank_total = 0.0
    mop_boundaries: set[tuple[int, ...]] = set()
    crf_boundaries: set[tuple[int, ...]] = set()
    expected_boundaries: set[tuple[int, ...]] = set()
    mop_syllables: set[tuple[int, ...]] = set()
    crf_syllables: set[tuple[int, ...]] = set()
    expected_syllables: set[tuple[int, ...]] = set()
    crf_errors: list[SyllabificationError] = []

    for held_out_index, example in enumerate(examples):
        word, phonemes, features, expected_labels = example
        training_examples = [
            item
            for index, item in enumerate(examples)
            if index != held_out_index
        ]
        tagger = _fit_tagger(training_examples)
        predicted_labels = tagger.tag(features)

        ipa = eng_to_ipa.cmu_to_ipa([[" ".join(phonemes)]])[0][0]
        mop_syllabification = syllabify_arpabet(" ".join(phonemes), ipa)
        mop_labels = _labels_for_syllables(
            phonemes,
            tuple(
                len(syllable.arpabet_phonemes)
                for syllable in mop_syllabification
            ),
        )

        expected = _boundary_positions(expected_labels)
        mop = _boundary_positions(mop_labels)
        predicted = _boundary_positions(predicted_labels)
        mop_correct += mop == expected
        crf_correct += predicted == expected
        mop_boundaries.update((held_out_index, position) for position in mop)
        crf_boundaries.update((held_out_index, position) for position in predicted)
        expected_boundaries.update((held_out_index, position) for position in expected)
        mop_syllables.update(
            (held_out_index, start, end)
            for start, end in _segments_for_labels(mop_labels)
        )
        crf_syllables.update(
            (held_out_index, start, end)
            for start, end in _segments_for_labels(predicted_labels)
        )
        expected_syllables.update(
            (held_out_index, start, end)
            for start, end in _segments_for_labels(expected_labels)
        )

        tagger.tag(features)
        alternatives = syllabify_arpabet_alternatives(
            " ".join(phonemes),
            ipa,
            limit=3,
        )
        available_labels = set(tagger.labels())
        ranked_alternatives: list[tuple[float, set[int]]] = []
        for alternative in alternatives:
            labels = _labels_for_syllables(
                phonemes,
                tuple(
                    len(syllable.arpabet_phonemes)
                    for syllable in alternative.syllables
                ),
            )
            score = (
                tagger.probability(labels)
                if set(labels).issubset(available_labels)
                else float("-inf")
            )
            ranked_alternatives.append(
                (
                    score,
                    _boundary_positions(labels),
                )
            )
        ranked_alternatives.sort(key=lambda item: item[0], reverse=True)
        for rank, (_, boundaries) in enumerate(ranked_alternatives, start=1):
            if boundaries == expected:
                crf_reciprocal_rank_total += 1 / rank
                break

        if predicted != expected:
            crf_errors.append(
                SyllabificationError(
                    word=word,
                    reference_syllables=_syllables_from_labels(
                        phonemes,
                        expected_labels,
                    ),
                    predicted_syllables=_syllables_from_labels(
                        phonemes,
                        predicted_labels,
                    ),
                )
            )

    mop_boundary_precision, mop_boundary_recall, mop_boundary_f1 = (
        _precision_recall_f1(mop_boundaries, expected_boundaries)
    )
    crf_boundary_precision, crf_boundary_recall, crf_boundary_f1 = (
        _precision_recall_f1(crf_boundaries, expected_boundaries)
    )
    mop_syllable_precision, mop_syllable_recall, mop_syllable_f1 = (
        _precision_recall_f1(mop_syllables, expected_syllables)
    )
    crf_syllable_precision, crf_syllable_recall, crf_syllable_f1 = (
        _precision_recall_f1(crf_syllables, expected_syllables)
    )

    return SyllabificationEvaluation(
        examples=len(examples),
        reference_boundaries=len(expected_boundaries),
        reference_syllables=len(expected_syllables),
        mop_exact_accuracy=mop_correct / len(examples),
        crf_exact_accuracy=crf_correct / len(examples),
        mop_boundary_precision=mop_boundary_precision,
        mop_boundary_recall=mop_boundary_recall,
        mop_boundary_f1=mop_boundary_f1,
        crf_boundary_precision=crf_boundary_precision,
        crf_boundary_recall=crf_boundary_recall,
        crf_boundary_f1=crf_boundary_f1,
        mop_syllable_precision=mop_syllable_precision,
        mop_syllable_recall=mop_syllable_recall,
        mop_syllable_f1=mop_syllable_f1,
        crf_syllable_precision=crf_syllable_precision,
        crf_syllable_recall=crf_syllable_recall,
        crf_syllable_f1=crf_syllable_f1,
        crf_mrr=crf_reciprocal_rank_total / len(examples),
        crf_errors=tuple(crf_errors),
    )


def _segments_for_labels(
    labels: list[str] | tuple[str, ...],
) -> tuple[tuple[int, int], ...]:
    segments: list[tuple[int, int]] = []
    start = 0
    for index, label in enumerate(labels):
        if label in {"E", "S"}:
            segments.append((start, index + 1))
            start = index + 1
    if start < len(labels):
        segments.append((start, len(labels)))
    return tuple(segments)


def _syllables_from_labels(
    phonemes: tuple[str, ...],
    labels: list[str] | tuple[str, ...],
) -> tuple[str, ...]:
    return tuple(
        " ".join(phonemes[start:end])
        for start, end in _segments_for_labels(labels)
    )
