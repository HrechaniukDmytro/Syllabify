from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from syllabify_core import (
    InvalidWordError,
    PronunciationNotFoundError,
    transcribe_word,
)

from .serializers import PronunciationRequestSerializer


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

    return Response(
        {
            "word": result.word,
            "ipa": result.ipa,
            "syllabified_ipa": result.syllabified_ipa,
            "syllables": [
                {"ipa": syllable.ipa, "cv_pattern": syllable.cv_pattern}
                for syllable in result.syllables
            ],
        }
    )
