"""Build a clean ``.ankiaddon`` archive from the repository."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"

# Runtime files and folders that belong in the add-on package.
RUNTIME_FILES = (
    "__init__.py",
    "anki_compat.py",
    "audio_function.py",
    "audio_ui.py",
    "dialogs.py",
    "logic.py",
    "tag_function.py",
    "tag_ui.py",
    "task_runner.py",
    "text_function.py",
    "text_ui.py",
    "manifest.json",
    "requirements.txt",
)
RUNTIME_DIRS = ("xlrd_local",)
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}


def _iter_files():
    for name in RUNTIME_FILES:
        path = ROOT / name
        if path.exists():
            yield path
    for dirname in RUNTIME_DIRS:
        directory = ROOT / dirname
        if not directory.exists():
            continue
        for path in sorted(directory.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                if path.suffix.lower() in EXCLUDED_SUFFIXES:
                    continue
                yield path


def build(output: Path | None = None) -> Path:
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    version = manifest.get("human_version", "0")
    output = output or (DIST / f"Batch-Edit-Tools-{version}.ankiaddon")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in _iter_files():
            archive.write(path, path.relative_to(ROOT).as_posix())
    return output


if __name__ == "__main__":
    built = build()
    print(f"Built {built}")
