from django.urls import path

from .views import cv_statistics, cv_statistics_csv, pronunciation


urlpatterns = [
    path("pronunciation/", pronunciation, name="pronunciation"),
    path("cv-statistics/", cv_statistics, name="cv-statistics"),
    path("cv-statistics/csv/", cv_statistics_csv, name="cv-statistics-csv"),
]
