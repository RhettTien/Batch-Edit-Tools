"""Build and validate a clean ``.ankiaddon`` archive from the repository."""

from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Iterable, List

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"

# Runtime files and folders that belong in the add-on package.
RUNTIME_FILES = (
    "__init__.py",
    "anki_compat.py",
    "audio_function.py",
    "audio_ui.py",
    "dialogs.py",
    "i18n.py",
    "logic.py",
    "tag_function.py",
    "tag_ui.py",
    "task_runner.py",
    "text_function.py",
    "text_ui.py",
    "manifest.json",
    "requirements.txt",
)
# ``LICENSE`` files in RUNTIME_DIRS are kept so third-party notices ship
# with the add-on archive; only compiled bytecode is excluded.
RUNTIME_DIRS = ("xlrd_local",)
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}
EXCLUDED_PARTS = {"__pycache__", "tests", "scripts", "dist", "screenshots", "screenshot"}
# Top-level entries that must never be in the archive.
FORBIDDEN_PREFIXES = ("tests/", "scripts/", "dist/", "screenshot/", "screenshots/")
MANIFEST_REQUIRED = {"package", "name"}
MANIFEST_TYPES = {
    "package": str,
    "name": str,
    "mod": (int, float),
    "conflicts": list,
    "min_point_version": (int, float),
    "max_point_version": (int, float),
    "branch_index": (int, float),
    "human_version": str,
    "homepage": str,
}
PACKAGE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class BuildError(Exception):
    """Raised when manifest validation or archive verification fails."""


def validate_manifest(manifest: object) -> dict:
    """Validate the manifest fields Anki requires and reject unknown shapes."""
    if not isinstance(manifest, dict):
        raise BuildError("manifest.json must be a JSON object.")
    missing = MANIFEST_REQUIRED - set(manifest)
    if missing:
        raise BuildError(f"manifest.json is missing required fields: {sorted(missing)}")
    for key, expected in MANIFEST_TYPES.items():
        if key not in manifest:
            continue
        value = manifest[key]
        if not isinstance(value, expected):
            raise BuildError(f"manifest.json field {key!r} has invalid type {type(value).__name__}")
    package = manifest["package"]
    if not isinstance(package, str) or not package.strip():
        raise BuildError("manifest.json 'package' must be a non-empty string.")
    if not PACKAGE_NAME_RE.fullmatch(package):
        raise BuildError(
            "manifest.json 'package' must only contain letters, digits, '.', '_' and '-'; "
            "path separators are not allowed."
        )
    if not manifest["name"].strip():
        raise BuildError("manifest.json 'name' must be a non-empty string.")
    conflicts = manifest.get("conflicts", [])
    if any(not isinstance(item, str) for item in conflicts):
        raise BuildError("manifest.json 'conflicts' must be a list of strings.")
    return manifest


def load_manifest() -> dict:
    path = ROOT / "manifest.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise BuildError("manifest.json not found.") from exc
    except json.JSONDecodeError as exc:
        raise BuildError(f"manifest.json is not valid JSON: {exc}") from exc
    return validate_manifest(data)


def _iter_files() -> Iterable[Path]:
    for name in RUNTIME_FILES:
        path = ROOT / name
        if not path.is_file():
            raise BuildError(f"Required runtime file is missing: {name}")
        yield path
    for dirname in RUNTIME_DIRS:
        directory = ROOT / dirname
        if not directory.is_dir():
            raise BuildError(f"Required runtime directory is missing: {dirname}")
        for path in sorted(directory.rglob("*")):
            if not path.is_file():
                continue
            relative_parts = path.relative_to(ROOT).parts
            if any(part in EXCLUDED_PARTS for part in relative_parts):
                continue
            if path.suffix.lower() in EXCLUDED_SUFFIXES:
                continue
            yield path


def _verify_archive(output: Path) -> None:
    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise BuildError("Archive contains duplicate entries.")
        for name in names:
            if name.startswith("/") or "\\" in name or ".." in Path(name).parts:
                raise BuildError(f"Unsafe archive entry: {name!r}")
            if name.startswith(FORBIDDEN_PREFIXES) or name.split("/", 1)[0] in EXCLUDED_PARTS:
                raise BuildError(f"Archive contains development files: {name!r}")
            if "/__pycache__/" in f"/{name}/" or name.endswith((".pyc", ".pyo")):
                raise BuildError(f"Archive contains bytecode: {name!r}")
        if "__init__.py" not in names:
            raise BuildError("Archive is missing top-level __init__.py.")
        if "manifest.json" not in names:
            raise BuildError("Archive is missing top-level manifest.json.")
        manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
        validate_manifest(manifest)
        for required in (
            "__init__.py",
            "i18n.py",
            "logic.py",
            "task_runner.py",
            "xlrd_local/LICENSE",
        ):
            if required not in names:
                raise BuildError(f"Archive is missing runtime module {required}.")


def build(output: Path | None = None) -> Path:
    manifest = load_manifest()
    version = str(manifest.get("human_version", "0"))
    output = output or (DIST / f"Batch-Edit-Tools-{version}.ankiaddon")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in _iter_files():
            archive.write(path, path.relative_to(ROOT).as_posix())
    _verify_archive(output)
    return output


def validate_only() -> None:
    """Validate manifest and source inputs without writing an archive."""
    load_manifest()
    files: List[str] = [path.relative_to(ROOT).as_posix() for path in _iter_files()]
    if "__init__.py" not in files or "manifest.json" not in files:
        raise BuildError("Runtime file list is incomplete.")


if __name__ == "__main__":
    try:
        validate_only()
        built = build()
    except BuildError as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
    print(f"Built {built}")
