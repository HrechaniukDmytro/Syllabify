import argparse
import os
import secrets
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parent
if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DJANGO_SECRET_KEY", secrets.token_urlsafe(48))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the local Syllabify API server."
    )
    parser.add_argument("--port", type=int, required=True)
    arguments = parser.parse_args()
    if not 1 <= arguments.port <= 65535:
        parser.error("--port must be between 1 and 65535.")

    import django
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from waitress import serve

    django.setup()
    call_command("migrate", interactive=False, verbosity=0)
    application = get_wsgi_application()
    print(
        f"Syllabify API listening on 127.0.0.1:{arguments.port}",
        flush=True,
    )
    serve(
        application,
        host="127.0.0.1",
        port=arguments.port,
        threads=4,
    )


if __name__ == "__main__":
    main()
