from django.urls import path

from .views import (
    cv_statistics,
    cv_statistics_csv,
    cv_statistics_json,
    pronunciation,
    pronunciation_audio,
    pronunciation_history,
)


urlpatterns = [
    path("pronunciation/", pronunciation, name="pronunciation"),
    path("history/", pronunciation_history, name="pronunciation-history"),
    path("pronunciation/audio/", pronunciation_audio, name="pronunciation-audio"),
    path("cv-statistics/", cv_statistics, name="cv-statistics"),
    path("cv-statistics/json/", cv_statistics_json, name="cv-statistics-json"),
    path("cv-statistics/csv/", cv_statistics_csv, name="cv-statistics-csv"),
]
