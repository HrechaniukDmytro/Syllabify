import csv
import subprocess
import sys
from pathlib import Path

from syllabify_core import (
    export_labeled_corpus,
    load_builtin_corpus,
    load_labeled_corpus,
)
import syllabify_core.crf_model as crf_model


CORE_ROOT = Path(__file__).resolve().parents[1]
EVALUATOR = CORE_ROOT / "scripts" / "evaluate_crf.py"


def _run_evaluator(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(EVALUATOR), *arguments],
        cwd=CORE_ROOT,
        capture_output=True,
        check=False,
        text=True,
    )


def test_builtin_corpus_contains_and_exports_500_records(tmp_path):
    export_path = tmp_path / "builtin.csv"
    examples = load_builtin_corpus()

    assert len(examples) == 500
    export_labeled_corpus(examples, export_path)

    with export_path.open(encoding="utf-8", newline="") as corpus_file:
        rows = list(csv.DictReader(corpus_file))

    assert len(rows) == 500
    assert set(rows[0]) == {"word", "arpabet_syllables"}


def test_frequency_selected_corpus_contains_500_verified_words():
    corpus_path = (
        CORE_ROOT
        / "src"
        / "syllabify_core"
        / "data"
        / "syllabified_cmudict_frequency_500.csv"
    )
    examples = load_labeled_corpus(corpus_path)
    words = {example[0] for example in examples}

    assert len(examples) == 500
    assert len(words) == 500
    assert {"about", "beautiful", "because"} <= words
    assert all(
        sum(label in {"B", "S"} for label in example[3]) >= 2
        for example in examples
    )


def test_combined_corpus_contains_980_unique_verified_words():
    corpus_path = (
        CORE_ROOT
        / "src"
        / "syllabify_core"
        / "data"
        / "syllabified_cmudict_combined_980.csv"
    )
    examples = load_labeled_corpus(corpus_path)
    words = {example[0] for example in examples}

    assert len(examples) == 980
    assert len(words) == 980
    assert {"about", "aceto", "beautiful"} <= words


def test_crf_features_include_mop_boundaries_and_sonority_changes():
    features = crf_model._feature_sequence(("ae1", "t", "r", "ih0"))

    assert features[1]["mop_boundary"] == 1
    assert features[2]["mop_boundary"] == 0
    assert features[2]["sonority_delta_before"] == 5


def test_cli_evaluates_and_exports_an_external_corpus(tmp_path):
    corpus_path = tmp_path / "source.csv"
    export_path = tmp_path / "validated.csv"
    corpus_path.write_text(
        "word,arpabet_syllables\n"
        'beautiful,"B Y UW1 | T AH0 | F AH0 L"\n'
        'secret,"S IY1 | K R IH0 T"\n',
        encoding="utf-8",
    )

    result = _run_evaluator(
        "--corpus",
        str(corpus_path),
        "--export-corpus",
        str(export_path),
    )

    assert result.returncode == 0, result.stderr
    assert f"Reference corpus: {corpus_path}" in result.stdout
    assert "Words: 2" in result.stdout
    assert "Reference syllable boundaries: 3" in result.stdout
    assert "Word-level exact match accuracy" in result.stdout
    assert "Boundary precision" in result.stdout
    assert "Boundary recall" in result.stdout
    assert "Boundary F1-score" in result.stdout
    assert "Syllable precision" in result.stdout
    assert "Syllable recall" in result.stdout
    assert "Syllable F1-score" in result.stdout
    assert "CRF mean reciprocal rank (MRR)" in result.stdout
    assert "CRF errors (" in result.stdout

    with export_path.open(encoding="utf-8", newline="") as corpus_file:
        rows = list(csv.DictReader(corpus_file))

    assert [row["word"] for row in rows] == ["beautiful", "secret"]
    assert rows[0]["arpabet_syllables"] == "b y uw1 | t ah0 | f ah0 l"
