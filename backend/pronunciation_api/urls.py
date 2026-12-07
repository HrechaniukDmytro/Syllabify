from django.urls import path

from .views import pronunciation


urlpatterns = [
    path("pronunciation/", pronunciation, name="pronunciation"),
]
