from dataclasses import asdict
import json

from syllabify_core import evaluate_builtin_corpus


if __name__ == "__main__":
    print(json.dumps(asdict(evaluate_builtin_corpus()), indent=2))
