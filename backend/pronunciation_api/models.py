from django.db import models


class PronunciationHistory(models.Model):
    word = models.CharField(max_length=100, unique=True)
    ipa = models.CharField(max_length=500)
    syllabified_ipa = models.CharField(max_length=500)
    cv_sequence = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

