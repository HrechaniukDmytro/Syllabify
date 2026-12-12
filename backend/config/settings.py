import os
import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    "SECRET_KEY",
    os.environ.get("DJANGO_SECRET_KEY", "local-development-key"),
)
DEBUG = os.environ.get(
    "DEBUG",
    os.environ.get("DJANGO_DEBUG", "false"),
).strip().lower() in {"1", "true", "yes", "on"}
allowed_hosts = os.environ.get("ALLOWED_HOSTS")
ALLOWED_HOSTS = (
    [host.strip() for host in allowed_hosts.split(",") if host.strip()]
    if allowed_hosts is not None
    else ["127.0.0.1", "localhost", "testserver"]
)
FRONTEND_DIST_DIR = Path(
    os.environ.get(
        "FRONTEND_DIST_DIR",
        str(BASE_DIR.parent / "frontend" / "dist"),
    )
)

INSTALLED_APPS = [
    "corsheaders",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "rest_framework",
    "pronunciation_api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = []

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

STATIC_URL = "/assets/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = (
    [FRONTEND_DIST_DIR / "assets"]
    if (FRONTEND_DIST_DIR / "assets").is_dir()
    else []
)
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

if getattr(sys, "frozen", False):
    if sys.platform == "win32":
        default_data_dir = Path(
            os.environ.get(
                "LOCALAPPDATA",
                Path.home() / "AppData" / "Local",
            )
        )
    elif sys.platform == "darwin":
        default_data_dir = Path.home() / "Library" / "Application Support"
    else:
        default_data_dir = Path(
            os.environ.get(
                "XDG_DATA_HOME",
                Path.home() / ".local" / "share",
            )
        )
    data_dir = Path(os.environ.get("SYLLABIFY_DATA_DIR", default_data_dir))
    data_dir = data_dir / "Syllabify"
    data_dir.mkdir(parents=True, exist_ok=True)
    DATABASES["default"]["NAME"] = data_dir / "db.sqlite3"

CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://tauri.localhost",
    "tauri://localhost",
]
