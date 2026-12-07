from django.urls import include, path


urlpatterns = [
    path("api/", include("pronunciation_api.urls")),
]
