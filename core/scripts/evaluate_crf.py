import argparse
from pathlib import Path

from syllabify_core import (
    CorpusFormatError,
    SyllabificationEvaluation,
    evaluate_labeled_corpus,
    export_labeled_corpus,
    load_builtin_corpus,
    load_labeled_corpus,
)


def _format_metric(value: float | None) -> str:
    return "-" if value is None else f"{value:.1%}"


def format_report(
    evaluation: SyllabificationEvaluation,
    corpus_name: str,
) -> str:
    rows = (
        (
            "Word-level exact match accuracy",
            evaluation.mop_exact_accuracy,
            evaluation.crf_exact_accuracy,
        ),
        (
            "Boundary precision",
            evaluation.mop_boundary_precision,
            evaluation.crf_boundary_precision,
        ),
        (
            "Boundary recall",
            evaluation.mop_boundary_recall,
            evaluation.crf_boundary_recall,
        ),
        (
            "Boundary F1-score",
            evaluation.mop_boundary_f1,
            evaluation.crf_boundary_f1,
        ),
        (
            "Syllable precision",
            evaluation.mop_syllable_precision,
            evaluation.crf_syllable_precision,
        ),
        (
            "Syllable recall",
            evaluation.mop_syllable_recall,
            evaluation.crf_syllable_recall,
        ),
        (
            "Syllable F1-score",
            evaluation.mop_syllable_f1,
            evaluation.crf_syllable_f1,
        ),
        ("CRF mean reciprocal rank (MRR)", None, evaluation.crf_mrr),
    )
    lines = [
        f"Reference corpus: {corpus_name}",
        f"Words: {evaluation.examples}",
        f"Reference syllable boundaries: {evaluation.reference_boundaries}",
        f"Reference syllables: {evaluation.reference_syllables}",
        "",
        f"{'Metric':37} {'MOP':>10} {'CRF':>10}",
        f"{'-' * 37} {'-' * 10} {'-' * 10}",
    ]
    lines.extend(
        f"{name:37} {_format_metric(mop):>10} {_format_metric(crf):>10}"
        for name, mop, crf in rows
    )
    lines.extend(("", f"CRF errors ({len(evaluation.crf_errors)}):"))
    if evaluation.crf_errors:
        lines.append("word | reference | CRF prediction")
        for error in evaluation.crf_errors:
            reference = " | ".join(error.reference_syllables)
            predicted = " | ".join(error.predicted_syllables)
            lines.append(f"{error.word} | {reference} | {predicted}")
    else:
        lines.append("(none)")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Compare MOP and CRF syllabification with leave-one-out "
            "cross-validation."
        )
    )
    parser.add_argument(
        "--corpus",
        type=Path,
        help=(
            "Optional validated CSV with word and arpabet_syllables columns. "
            "Separate phones with spaces and syllables with '|'."
        ),
    )
    parser.add_argument(
        "--export-corpus",
        type=Path,
        help=(
            "Export the active validated reference corpus as "
            "word,arpabet_syllables CSV."
        ),
    )
    arguments = parser.parse_args()

    try:
        examples = (
            load_builtin_corpus()
            if arguments.corpus is None
            else load_labeled_corpus(arguments.corpus)
        )
        if arguments.export_corpus is not None:
            export_labeled_corpus(examples, arguments.export_corpus)
        evaluation = evaluate_labeled_corpus(examples)
    except (CorpusFormatError, OSError) as error:
        parser.error(str(error))

    corpus_name = (
        "built-in"
        if arguments.corpus is None
        else str(arguments.corpus)
    )
    print(format_report(evaluation, corpus_name))
    if arguments.export_corpus is not None:
        print(f"\nExported reference corpus: {arguments.export_corpus}")


if __name__ == "__main__":
    main()
