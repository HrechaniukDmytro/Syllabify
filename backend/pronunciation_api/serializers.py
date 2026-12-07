from rest_framework import serializers


class PronunciationRequestSerializer(serializers.Serializer):
    word = serializers.CharField(
        allow_blank=False,
        max_length=100,
        trim_whitespace=True,
    )
