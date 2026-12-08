from rest_framework import serializers

from syllabify_core import MAX_WORDS_PER_ANALYSIS


class PronunciationRequestSerializer(serializers.Serializer):
    word = serializers.CharField(
        allow_blank=False,
        max_length=100,
        trim_whitespace=True,
    )


class CVStatisticsRequestSerializer(serializers.Serializer):
    words = serializers.ListField(
        child=serializers.CharField(
            allow_blank=False,
            max_length=100,
            trim_whitespace=True,
        ),
        allow_empty=False,
        max_length=MAX_WORDS_PER_ANALYSIS,
    )
