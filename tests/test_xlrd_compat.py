"""Regression tests for the bundled xlrd_local and spreadsheet word lists."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from xlrd_local import open_workbook  # noqa: E402
import xlrd_local  # noqa: E402


def make_minimal_xlsx(path: Path) -> None:
    """Write a tiny xlsx without external dependencies."""
    files = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
            "</Types>"
        ),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        ),
        "xl/workbook.xml": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Words" sheetId="1" r:id="rId1"/></sheets></workbook>'
        ),
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
            "</Relationships>"
        ),
        "xl/sharedStrings.xml": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="3" uniqueCount="3">'
            "<si><t>apple</t></si><si><t>banana</t></si><si><t>\u4e2d\u6587</t></si></sst>"
        ),
        "xl/worksheets/sheet1.xml": (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
            '<row r="1"><c r="A1" t="s"><v>0</v></c></row>'
            '<row r="2"><c r="A2" t="s"><v>1</v></c></row>'
            '<row r="3"><c r="A3"><v>42</v></c></row>'
            '<row r="4"><c r="A4" t="s"><v>2</v></c></row>'
            '<row r="5"><c r="A5" t="inlineStr"><is><t>cherry</t></is></c></row>'
            "</sheetData></worksheet>"
        ),
    }
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)


class XlrdCompatTests(unittest.TestCase):
    def test_reads_minimal_xlsx(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "words.xlsx"
        make_minimal_xlsx(path)
        book = open_workbook(str(path))
        sheet = book.sheet_by_index(0)
        self.assertEqual(sheet.name, "Words")
        values = [sheet.row_values(i)[0] for i in range(sheet.nrows)]
        self.assertEqual(values, ["apple", "banana", 42.0, "\u4e2d\u6587", "cherry"])

    def test_closes_zip_archive(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "words.xlsx"
        make_minimal_xlsx(path)
        original = xlrd_local.zipfile.ZipFile
        opened = []

        class TrackingZip:
            def __init__(self, *args, **kwargs):
                self.inner = original(*args, **kwargs)
                self.closed = False
                opened.append(self)

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def close(self):
                self.closed = True
                self.inner.close()

        xlrd_local.zipfile.ZipFile = TrackingZip  # type: ignore[assignment]
        try:
            open_workbook(str(path))
        finally:
            xlrd_local.zipfile.ZipFile = original  # type: ignore[assignment]
        self.assertEqual(len(opened), 1)
        self.assertTrue(opened[0].closed)

    def test_load_word_list_from_xlsx(self) -> None:
        name = "bet_xlrd_test"
        if name not in sys.modules:
            spec = importlib.util.spec_from_file_location(
                name, str(ROOT / "__init__.py"), submodule_search_locations=[str(ROOT)]
            )
            module = importlib.util.module_from_spec(spec)
            module.__package__ = name
            sys.modules[name] = module
            aqt = sys.modules.setdefault("aqt", types.ModuleType("aqt"))
            aqt.__getattr__ = lambda attr: types.SimpleNamespace()  # type: ignore[attr-defined]
        from bet_xlrd_test import tag_function  # noqa: E402

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "words.xlsx"
        make_minimal_xlsx(path)
        words = tag_function.load_word_list(str(path))
        self.assertEqual(words, ["apple", "banana", "42", "\u4e2d\u6587", "cherry"])


if __name__ == "__main__":
    unittest.main()
