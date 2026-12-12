import csv
from io import StringIO

from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from syllabify_core import (
    CorpusFormatError,
    EspeakPhonemizationError,
    EspeakNGUnavailableError,
    InvalidWordError,
    CVStatisticsReport,
    Pronunciation,
    PronunciationNotFoundError,
    SpeechSynthesisError,
    analyze_words,
    synthesize_phonemes,
    synthesize_pronunciation,
    synthesize_syllables,
    transcribe_word,
)

from .models import PronunciationHistory
from .serializers import (
    CVStatisticsRequestSerializer,
    PronunciationAudioRequestSerializer,
    PronunciationRequestSerializer,
)


def _serialize_pronunciation(result: Pronunciation) -> dict[str, object]:
    return {
        "word": result.word,
        "ipa": result.ipa,
        "pronunciation_source": result.pronunciation_source,
        "syllabified_ipa": result.syllabified_ipa,
        "syllables": [
            {"ipa": syllable.ipa, "cv_pattern": syllable.cv_pattern}
            for syllable in result.syllables
        ],
        "alternatives": [
            {
                "probability": alternative.probability,
                "syllabified_ipa": ".".join(
                    syllable.ipa
                    for syllable in alternative.syllables
                ),
                "syllables": [
                    {
                        "ipa": syllable.ipa,
                        "cv_pattern": syllable.cv_pattern,
                    }
                    for syllable in alternative.syllables
                ],
            }
            for alternative in result.alternatives
        ],
    }


def _serialize_cv_statistics(report: CVStatisticsReport) -> dict[str, object]:
    return {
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


def _analyze_word_list(
    data: object,
) -> tuple[CVStatisticsReport | None, Response | None]:
    serializer = CVStatisticsRequestSerializer(data=data)
    if not serializer.is_valid():
        return None, Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        report = analyze_words(serializer.validated_data["words"])
    except InvalidWordError:
        return None, Response(
            {"detail": "Введи список окремих англійських слів літерами A-Z."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    except EspeakNGUnavailableError as error:
        return None, Response(
            {
                "detail": (
                    "Для оцінки вимови невідомого слова потрібен eSpeak NG: "
                    f"{error}"
                )
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    except EspeakPhonemizationError as error:
        return None, Response(
            {"detail": f"Не вдалося оцінити вимову слова: {error}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    except PronunciationNotFoundError as error:
        return None, Response(
            {
                "detail": (
                    f"У словнику вимови не знайдено слово «{error.word}»."
                )
            },
            status=status.HTTP_404_NOT_FOUND,
        )
    except CorpusFormatError as error:
        return None, Response(
            {"detail": f"Некоректний корпус для навчання CRF: {error}"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return report, None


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
    except EspeakNGUnavailableError as error:
        return Response(
            {
                "detail": (
                    "Для оцінки вимови невідомого слова потрібен eSpeak NG: "
                    f"{error}"
                )
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    except EspeakPhonemizationError as error:
        return Response(
            {"detail": f"Не вдалося оцінити вимову слова: {error}"},
            status=status.HTTP_502_BAD_GATEWAY,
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
    except CorpusFormatError as error:
        return Response(
            {"detail": f"Некоректний корпус для навчання CRF: {error}"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    PronunciationHistory.objects.update_or_create(
        word=result.word,
        defaults={
            "ipa": result.ipa,
            "syllabified_ipa": result.syllabified_ipa,
            "pronunciation_source": result.pronunciation_source,
            "cv_sequence": [
                syllable.cv_pattern
                for syllable in result.syllables
            ],
        },
    )
    return Response(_serialize_pronunciation(result))


@api_view(["GET", "DELETE"])
def pronunciation_history(request: Request) -> Response:
    if request.method == "DELETE":
        PronunciationHistory.objects.all().delete()
        return Response({"deleted": True})

    history = [
        {
            "word": item.word,
            "ipa": item.ipa,
            "syllabified_ipa": item.syllabified_ipa,
            "pronunciation_source": item.pronunciation_source,
            "cv_sequence": item.cv_sequence,
            "created_at": item.created_at.isoformat(),
        }
        for item in PronunciationHistory.objects.all()[:20]
    ]
    return Response({"history": history})


@api_view(["POST"])
def pronunciation_audio(request: Request) -> HttpResponse | Response:
    serializer = PronunciationAudioRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    try:
        result = transcribe_word(serializer.validated_data["word"])
    except InvalidWordError:
        return Response(
            {"detail": "Введи одне англійське слово літерами A-Z."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    except EspeakNGUnavailableError as error:
        return Response(
            {
                "detail": (
                    "Для оцінки вимови невідомого слова потрібен eSpeak NG: "
                    f"{error}"
                )
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    except EspeakPhonemizationError as error:
        return Response(
            {"detail": f"Не вдалося оцінити вимову слова: {error}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    except PronunciationNotFoundError as error:
        return Response(
            {
                "detail": (
                    "У словнику вимови не знайдено слово "
                    f"«{error.word}»."
                )
            },
            status=status.HTTP_404_NOT_FOUND,
        )
    except CorpusFormatError as error:
        return Response(
            {"detail": f"Некоректний корпус для навчання CRF: {error}"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    alternative_index = serializer.validated_data.get("alternative_index")
    if (
        alternative_index is not None
        and alternative_index > len(result.alternatives)
    ):
        return Response(
            {
                "detail": (
                    f"У слова «{result.word}» лише "
                    f"{len(result.alternatives)} варіанти поділу."
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    syllables = (
        result.alternatives[alternative_index - 1].syllables
        if alternative_index is not None
        else result.syllables
    )
    syllable_index = serializer.validated_data.get("syllable_index")
    if syllable_index is not None and syllable_index > len(syllables):
        return Response(
            {
                "detail": (
                    f"У слові «{result.word}» лише {len(syllables)} "
                    "склади."
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        if alternative_index is not None and syllable_index is None:
            audio = synthesize_syllables(
                tuple(syllable.arpabet_phonemes for syllable in syllables)
            )
        elif syllable_index is None:
            audio = synthesize_pronunciation(result)
        else:
            audio = synthesize_phonemes(
                syllables[syllable_index - 1].arpabet_phonemes
            )
    except EspeakNGUnavailableError as error:
        return Response(
            {"detail": f"Озвучення недоступне: {error}"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    except SpeechSynthesisError as error:
        return Response(
            {"detail": f"Не вдалося створити аудіо: {error}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    response = HttpResponse(audio, content_type="audio/wav")
    filename = (
        f"{result.word}-alternative-{alternative_index}.wav"
        if alternative_index is not None
        else f"{result.word}.wav"
    )
    response["Content-Disposition"] = (
        f'inline; filename="{filename}"'
    )
    return response


@api_view(["POST"])
def cv_statistics(request: Request) -> Response:
    report, error_response = _analyze_word_list(request.data)
    if error_response is not None:
        return error_response
    if report is None:
        raise RuntimeError("The CV statistics report was not created.")

    return Response(_serialize_cv_statistics(report))


@api_view(["POST"])
def cv_statistics_json(request: Request) -> Response:
    report, error_response = _analyze_word_list(request.data)
    if error_response is not None:
        return error_response
    if report is None:
        raise RuntimeError("The CV statistics report was not created.")

    response = Response(_serialize_cv_statistics(report))
    response["Content-Disposition"] = (
        'attachment; filename="syllabify-cv-statistics.json"'
    )
    return response


@api_view(["POST"])
def cv_statistics_csv(request: Request) -> Response | HttpResponse:
    report, error_response = _analyze_word_list(request.data)
    if error_response is not None:
        return error_response
    if report is None:
        raise RuntimeError("The CV statistics report was not created.")

    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(
        [
            "word",
            "word_ipa",
            "pronunciation_source",
            "syllable_index",
            "sequence_position",
            "syllable_ipa",
            "cv_pattern",
            "pattern_frequency",
            "pattern_positions",
            "pattern_intervals",
        ]
    )

    frequencies = {
        frequency.pattern: frequency
        for frequency in report.frequencies
    }
    sequence_position = 0
    for word in report.words:
        for syllable_index, syllable in enumerate(word.syllables, start=1):
            sequence_position += 1
            frequency = frequencies[syllable.cv_pattern]
            writer.writerow(
                [
                    word.word,
                    word.ipa,
                    word.pronunciation_source,
                    syllable_index,
                    sequence_position,
                    syllable.ipa,
                    syllable.cv_pattern,
                    frequency.count,
                    ";".join(map(str, frequency.positions)),
                    ";".join(map(str, frequency.intervals)),
                ]
            )

    response = HttpResponse(
        f"\ufeff{output.getvalue()}",
        content_type="text/csv; charset=utf-8",
    )
    response["Content-Disposition"] = (
        'attachment; filename="syllabify-cv-statistics.csv"'
    )
    return response
