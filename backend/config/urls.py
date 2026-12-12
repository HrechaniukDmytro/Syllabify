from django.conf import settings
from django.http import FileResponse, Http404
from django.urls import include, path, re_path


def frontend_index(_request):
    index_path = settings.FRONTEND_DIST_DIR / "index.html"
    try:
        return FileResponse(index_path.open("rb"), content_type="text/html")
    except FileNotFoundError as error:
        raise Http404 from error


urlpatterns = [
    path("api/", include("pronunciation_api.urls")),
    re_path(r"^(?!api(?:/|$)).*$", frontend_index, name="frontend"),
]
