import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
CORE_SOURCE_DIR = ROOT_DIR / "core" / "src"
CORE_DATA_DIR = (
    CORE_SOURCE_DIR
    / "syllabify_core"
    / "data"
)
TAURI_DIR = ROOT_DIR / "frontend" / "src-tauri"
BUILD_DIR = TAURI_DIR / "target" / "sidecar"
DIST_DIR = BUILD_DIR / "dist"
WORK_DIR = BUILD_DIR / "work"


def rust_host_tuple() -> str:
    rustc = shutil.which("rustc")
    if rustc is None:
        cargo_bin = Path.home() / ".cargo" / "bin"
        candidates = [cargo_bin / "rustc.exe", cargo_bin / "rustc"]
        rustc = next(
            (str(candidate) for candidate in candidates if candidate.is_file()),
            None,
        )
    if rustc is None:
        raise RuntimeError("Rust is required to determine the Tauri target.")

    result = subprocess.run(
        [rustc, "--print", "host-tuple"],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def main() -> None:
    target = rust_host_tuple()
    arguments = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "--onefile",
        "--name",
        "syllabify-api",
        "--distpath",
        str(DIST_DIR),
        "--workpath",
        str(WORK_DIR),
        "--specpath",
        str(BUILD_DIR),
        "--paths",
        str(BACKEND_DIR),
        "--paths",
        str(CORE_SOURCE_DIR),
        "--add-data",
        f"{CORE_DATA_DIR}{os.pathsep}syllabify_core/data",
        "--collect-all",
        "eng_to_ipa",
        "--collect-all",
        "pycrfsuite",
        "--collect-submodules",
        "django",
        "--collect-submodules",
        "whitenoise",
        "--collect-submodules",
        "rest_framework",
        "--collect-submodules",
        "config",
        "--collect-submodules",
        "pronunciation_api",
        str(BACKEND_DIR / "desktop_server.py"),
    ]
    environment = os.environ.copy()
    environment["DJANGO_SETTINGS_MODULE"] = "config.settings"
    subprocess.run(
        arguments,
        check=True,
        cwd=ROOT_DIR,
        env=environment,
    )

    extension = ".exe" if sys.platform == "win32" else ""
    binary_name = f"syllabify-api-{target}{extension}"
    binary_path = DIST_DIR / f"syllabify-api{extension}"
    sidecar_directory = TAURI_DIR / "binaries"
    sidecar_directory.mkdir(parents=True, exist_ok=True)
    shutil.copy2(binary_path, sidecar_directory / binary_name)
    print(f"Built Tauri sidecar: {sidecar_directory / binary_name}")


if __name__ == "__main__":
    main()
