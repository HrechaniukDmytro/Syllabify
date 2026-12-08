from django.urls import path

from .views import cv_statistics, pronunciation


urlpatterns = [
    path("pronunciation/", pronunciation, name="pronunciation"),
    path("cv-statistics/", cv_statistics, name="cv-statistics"),
]
