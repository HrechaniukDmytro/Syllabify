import math
import tempfile
from dataclasses import replace
from pathlib import Path

import pycrfsuite

from syllabify_core.syllabification import (
    SyllabificationAlternative,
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


def _load_training_data() -> tuple[
    list[list[dict[str, str | int]]],
    list[list[str]],
]:
    import eng_to_ipa

    feature_sequences: list[list[dict[str, str | int]]] = []
    label_sequences: list[list[str]] = []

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
        feature_sequences.append(_feature_sequence(flat_phonemes))
        label_sequences.append(_labels_for_syllables(flat_phonemes, lengths))

    return feature_sequences, label_sequences


def _train_tagger() -> pycrfsuite.Tagger | None:
    global _CRF_TAGGER

    if _CRF_TAGGER is not None:
        return _CRF_TAGGER

    feature_sequences, label_sequences = _load_training_data()
    if not feature_sequences:
        return None

    trainer = pycrfsuite.Trainer(algorithm="lbfgs", verbose=False)
    trainer.set("c1", "0.1")
    trainer.set("c2", "0.1")
    trainer.set("max_iterations", "50")
    trainer.set("feature.possible_transitions", "1")

    for features, labels in zip(feature_sequences, label_sequences):
        trainer.append(features, labels)

    with tempfile.TemporaryDirectory() as temporary_directory:
        model_path = Path(temporary_directory) / "builtin-syllabification.crfsuite"
        trainer.train(str(model_path))
        tagger = pycrfsuite.Tagger()
        tagger.open(str(model_path))
        _CRF_TAGGER = tagger
        return _CRF_TAGGER


def rescore_syllabification_alternatives(
    phonemes: tuple[str, ...],
    alternatives: tuple[SyllabificationAlternative, ...],
) -> tuple[SyllabificationAlternative, ...]:
    if len(alternatives) < 2:
        return alternatives

    tagger = _train_tagger()
    if tagger is None:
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

        score = sum(
            math.log(max(tagger.marginal(label, index), 1e-12))
            for index, label in enumerate(labels)
        )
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
