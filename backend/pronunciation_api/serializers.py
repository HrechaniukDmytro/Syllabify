from rest_framework import serializers

from syllabify_core import MAX_WORDS_PER_ANALYSIS


class PronunciationRequestSerializer(serializers.Serializer):
    word = serializers.CharField(
        allow_blank=False,
        max_length=100,
        trim_whitespace=True,
    )


class PronunciationAudioRequestSerializer(PronunciationRequestSerializer):
    syllable_index = serializers.IntegerField(min_value=1, required=False)
    alternative_index = serializers.IntegerField(min_value=1, required=False)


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
