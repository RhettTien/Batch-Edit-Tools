"""Tests for the add-on packaging script."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_addon  # noqa: E402


class BuildAddonTests(unittest.TestCase):
    def test_manifest_validation_rejects_bad_input(self) -> None:
        for bad in (
            {},
            {"name": "x"},
            {"package": "a", "name": ""},
            {"package": "../evil", "name": "x"},
            {"package": "a/b", "name": "x"},
            {"package": "a", "name": 123},
            {"package": "a", "name": "x", "conflicts": "no"},
        ):
            with self.assertRaises(build_addon.BuildError, msg=repr(bad)):
                build_addon.validate_manifest(bad)

    def test_manifest_validation_accepts_valid(self) -> None:
        manifest = build_addon.validate_manifest(
            {"package": "1609139780", "name": "Batch Edit Tools"}
        )
        self.assertEqual(manifest["package"], "1609139780")

    def test_archive_verification_rejects_dev_files(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        good = tmp / "good.ankiaddon"
        with zipfile.ZipFile(good, "w") as archive:
            archive.writestr("__init__.py", "")
            archive.writestr("manifest.json", json.dumps({"package": "a", "name": "b"}))
        with self.assertRaises(build_addon.BuildError):
            build_addon._verify_archive(good)
        bad = tmp / "bad.ankiaddon"
        with zipfile.ZipFile(bad, "w") as archive:
            archive.writestr("__init__.py", "")
            archive.writestr("manifest.json", json.dumps({"package": "a", "name": "b"}))
            archive.writestr("tests/test_x.py", "")
        with self.assertRaises(build_addon.BuildError):
            build_addon._verify_archive(bad)

    def test_build_creates_clean_archive(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        output = build_addon.build(tmp / "test.ankiaddon")
        self.assertTrue(output.exists())
        with zipfile.ZipFile(output) as archive:
            names = archive.namelist()
            license_text = archive.read("xlrd_local/LICENSE").decode("utf-8")
        self.assertIn("__init__.py", names)
        self.assertIn("manifest.json", names)
        self.assertIn("i18n.py", names)
        self.assertIn("xlrd_local/LICENSE", names)
        self.assertIn("Stephen John Machin", license_text)
        self.assertIn("David Giffin", license_text)
        self.assertFalse(any(name.startswith(("tests/", "scripts/", "dist/")) for name in names))
        self.assertFalse(any("__pycache__" in name or name.endswith(".pyc") for name in names))


if __name__ == "__main__":
    unittest.main()
