import argparse
from dataclasses import asdict
import json
from pathlib import Path

from syllabify_core import (
    CorpusFormatError,
    evaluate_builtin_corpus,
    evaluate_labeled_corpus,
    load_labeled_corpus,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate CRF syllabification against the MOP baseline."
    )
    parser.add_argument(
        "--corpus",
        type=Path,
        help=(
            "Optional CSV with word and arpabet_syllables columns. "
            "Separate phones with spaces and syllables with '|'."
        ),
    )
    arguments = parser.parse_args()

    try:
        evaluation = (
            evaluate_builtin_corpus()
            if arguments.corpus is None
            else evaluate_labeled_corpus(load_labeled_corpus(arguments.corpus))
        )
    except CorpusFormatError as error:
        parser.error(str(error))

    print(json.dumps(asdict(evaluation), indent=2))


if __name__ == "__main__":
    main()
