import csv
import subprocess
import sys
from pathlib import Path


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


def test_cli_reports_and_exports_the_active_builtin_corpus(tmp_path):
    export_path = tmp_path / "builtin.csv"

    result = _run_evaluator("--export-corpus", str(export_path))

    assert result.returncode == 0, result.stderr
    assert "Reference corpus: built-in" in result.stdout
    assert "Reference syllable boundaries:" in result.stdout
    assert "Word-level exact match accuracy" in result.stdout
    assert "Boundary precision" in result.stdout
    assert "Syllable F1-score" in result.stdout
    assert "CRF mean reciprocal rank (MRR)" in result.stdout
    assert "CRF errors (" in result.stdout

    with export_path.open(encoding="utf-8", newline="") as corpus_file:
        rows = list(csv.DictReader(corpus_file))

    assert len(rows) == 23
    assert set(rows[0]) == {"word", "arpabet_syllables"}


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

    with export_path.open(encoding="utf-8", newline="") as corpus_file:
        rows = list(csv.DictReader(corpus_file))

    assert [row["word"] for row in rows] == ["beautiful", "secret"]
    assert rows[0]["arpabet_syllables"] == "b y uw1 | t ah0 | f ah0 l"
