from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from syllabify_core import (
    InvalidWordError,
    Pronunciation,
    PronunciationNotFoundError,
    analyze_words,
    transcribe_word,
)

from .serializers import (
    CVStatisticsRequestSerializer,
    PronunciationRequestSerializer,
)


def _serialize_pronunciation(result: Pronunciation) -> dict[str, object]:
    return {
        "word": result.word,
        "ipa": result.ipa,
        "syllabified_ipa": result.syllabified_ipa,
        "syllables": [
            {"ipa": syllable.ipa, "cv_pattern": syllable.cv_pattern}
            for syllable in result.syllables
        ],
    }


@api_view(["POST"])
def pronunciation(request: Request) -> Response:
    serializer = PronunciationRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        result = transcribe_word(serializer.validated_data["word"])
    except InvalidWordError:
        return Response(
            {"detail": "Введи одне англійське слово літерами A-Z."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    except PronunciationNotFoundError:
        return Response(
            {
                "detail": (
                    "У словнику вимови не знайдено слово "
                    f"«{serializer.validated_data['word']}»."
                )
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    return Response(_serialize_pronunciation(result))


@api_view(["POST"])
def cv_statistics(request: Request) -> Response:
    serializer = CVStatisticsRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        report = analyze_words(serializer.validated_data["words"])
    except InvalidWordError:
        return Response(
            {"detail": "Введи список окремих англійських слів літерами A-Z."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    except PronunciationNotFoundError as error:
        return Response(
            {
                "detail": (
                    f"У словнику вимови не знайдено слово «{error.word}»."
                )
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    return Response(
        {
            "words": [
                _serialize_pronunciation(word)
                for word in report.words
            ],
            "syllable_sequence": list(report.syllable_sequence),
            "total_syllables": report.total_syllables,
            "frequencies": [
                {
                    "pattern": frequency.pattern,
                    "count": frequency.count,
                    "positions": list(frequency.positions),
                    "intervals": list(frequency.intervals),
                }
                for frequency in report.frequencies
            ],
        }
    )
