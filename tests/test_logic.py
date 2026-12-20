"""Unit tests for pure-Python helpers (run with ``python -m unittest``)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import logic
from i18n import _EN, _ZH, set_language, tr, refresh_language
from logic import (
    BatchResult,
    ValidationError,
    build_audio_filename,
    build_audio_stem,
    build_audio_url,
    cell_to_word,
    compute_replacement,
    decode_text_bytes,
    dedupe_word_list,
    escape_search_term,
    field_search,
    is_plausible_word,
    normalize_word_list_path,
    parse_media_response,
    parse_text_word_list,
    tag_search,
    validate_audio_template,
    validate_audio_url,
    validate_sleep_ms,
    validate_sound_type,
)


class WordListTests(unittest.TestCase):
    def test_path_suffix_case_insensitive(self) -> None:
        self.assertEqual(normalize_word_list_path("C:/a/B.TXT"), "C:/a/B.TXT")
        with self.assertRaises(ValidationError):
            normalize_word_list_path("C:/a/B.csv")
        with self.assertRaises(ValidationError):
            normalize_word_list_path("")

    def test_parse_text_handles_bom_and_blank_lines(self) -> None:
        self.assertEqual(
            parse_text_word_list("\ufeffapple\n\n  banana \r\ncherry\n"),
            ["apple", "banana", "cherry"],
        )

    def test_decode_text_encodings(self) -> None:
        self.assertIn("word", decode_text_bytes("word\n".encode("utf-8")))
        self.assertIn("word", decode_text_bytes(b"\xef\xbb\xbfword\n"))
        self.assertIn("\u4e2d\u6587", decode_text_bytes("\u4e2d\u6587".encode("gb18030")))

    def test_cell_to_word(self) -> None:
        self.assertEqual(cell_to_word(None), "")
        self.assertEqual(cell_to_word("  hi "), "hi")
        self.assertEqual(cell_to_word(3.0), "3")
        self.assertEqual(cell_to_word(3.5), "3.5")
        self.assertEqual(cell_to_word(123), "123")

    def test_dedupe_preserves_order(self) -> None:
        self.assertEqual(dedupe_word_list(["b", "a", "b", "c"]), ["b", "a", "c"])


class SearchTests(unittest.TestCase):
    def test_escape_terms(self) -> None:
        self.assertEqual(escape_search_term("hello"), "hello")
        # Spaces inside a quoted term are literal in Anki's parser.
        self.assertEqual(escape_search_term("hello world"), '"hello world"')
        self.assertEqual(escape_search_term("a_b*c"), "a\\_b\\*c")
        self.assertEqual(escape_search_term("-word"), "\\-word")
        self.assertEqual(escape_search_term("a(b)"), "a\\(b\\)")
        self.assertEqual(
            escape_search_term('say "hi" now'), '"say \\"hi\\" now"'
        )

    def test_field_and_tag_search(self) -> None:
        self.assertEqual(field_search("Front", "hello"), "Front:hello")
        self.assertEqual(field_search("My Field", "hello"), '"My Field:hello"')
        self.assertEqual(tag_search("marked"), "tag:marked")
        with self.assertRaises(ValidationError):
            field_search("", "x")


class ReplacementTests(unittest.TestCase):
    def test_plain_text_replacement_escapes_and_linebreaks(self) -> None:
        new, changed = compute_replacement(
            "I like cats.", "cats", "dogs\n<b>", is_html=False, clear=False
        )
        self.assertTrue(changed)
        self.assertEqual(new, "I like dogs<br>&lt;b&gt;.")

    def test_html_replacement_is_verbatim(self) -> None:
        new, changed = compute_replacement(
            "<b>cat</b>", "cat", "<i>dog</i>", is_html=True, clear=False
        )
        self.assertTrue(changed)
        self.assertEqual(new, "<b><i>dog</i></b>")

    def test_no_match_is_unchanged(self) -> None:
        new, changed = compute_replacement("abc", "x", "y", is_html=False, clear=False)
        self.assertFalse(changed)
        self.assertEqual(new, "abc")

    def test_clear(self) -> None:
        self.assertEqual(compute_replacement("abc", "", "", is_html=False, clear=True), ("", True))
        self.assertEqual(compute_replacement("", "", "", is_html=False, clear=True), ("", False))

    def test_empty_old_text_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            compute_replacement("abc", "", "x", is_html=False, clear=False)


class AudioHelperTests(unittest.TestCase):
    def test_filename_sanitizes_path_traversal(self) -> None:
        name = build_audio_filename("../../etc/passwd", "../../evil", "0")
        self.assertNotIn("/", name)
        self.assertNotIn("\\", name)
        self.assertTrue(name.endswith(".mp3"))
        self.assertNotIn("..", name)

    def test_stem_is_stable(self) -> None:
        stem = build_audio_stem("hello", "PRE_", "1")
        self.assertEqual(stem, "PRE_hello_1")

    def test_url_legacy_and_template(self) -> None:
        legacy = build_audio_url(logic.DEFAULT_AUDIO_API, "don't", "0")
        self.assertEqual(
            legacy, "https://dict.youdao.com/dictvoice?audio=don%27t&type=0"
        )
        template = build_audio_url(
            "https://example.com/{word}?type={type}", "hi there", "1"
        )
        self.assertEqual(template, "https://example.com/hi%20there?type=1")

    def test_validation_helpers(self) -> None:
        self.assertEqual(validate_sound_type(""), "0")
        self.assertEqual(validate_sound_type("1"), "1")
        with self.assertRaises(ValidationError):
            validate_sound_type("0&x=")
        self.assertEqual(validate_sleep_ms(""), 198)
        self.assertEqual(validate_sleep_ms("10"), 10)
        with self.assertRaises(ValidationError):
            validate_sleep_ms("-1")
        with self.assertRaises(ValidationError):
            validate_audio_url("ftp://example.com/x")

    def test_audio_template_validation(self) -> None:
        self.assertEqual(
            validate_audio_template("https://example.com/?audio="),
            "https://example.com/?audio=",
        )
        self.assertEqual(
            validate_audio_template("https://example.com/{word}?type={type}"),
            "https://example.com/{word}?type={type}",
        )
        for bad in (
            "https://example.com/{unknown}",
            "https://example.com/{word",
            "https://example.com/word}",
            "https://example.com/{word!r}",
            "https://example.com/{word:>10}",
        ):
            with self.assertRaises(ValidationError, msg=bad):
                validate_audio_template(bad)

    def test_parse_media_response(self) -> None:
        self.assertEqual(parse_media_response(b"ID3\x04" + b"0" * 100, "audio/mpeg", "u"), ".mp3")
        self.assertEqual(parse_media_response(b"OggS" + b"0" * 100, "", "u"), ".ogg")
        with self.assertRaises(ValidationError):
            parse_media_response(b"<html>error</html>", "text/html", "u")
        with self.assertRaises(ValidationError):
            parse_media_response(b"", "audio/mpeg", "u")

    def test_plausible_word(self) -> None:
        for word in ("hello", "don't", "ice-cream", "\u4e2d\u6587", "caf\u00e9"):
            self.assertTrue(is_plausible_word(word), word)
        for word in ("", "two words", "<b>hi</b>", "-lead", "trail-", "1a?"):
            self.assertFalse(is_plausible_word(word), word)


class BatchResultTests(unittest.TestCase):
    def test_message(self) -> None:
        result = BatchResult(updated=2, skipped=1, total=4, failed=["x"])
        text = result.format_message("Updated notes")
        self.assertIn("Updated notes: 2", text)
        self.assertIn("Skipped notes: 1", text)


class LocalizationTests(unittest.TestCase):
    def tearDown(self) -> None:
        set_language(None)

    def test_tables_have_the_same_keys(self) -> None:
        self.assertEqual(set(_EN), set(_ZH))

    def test_language_switches_english_and_chinese(self) -> None:
        set_language("en")
        self.assertEqual(tr("menu.title"), "Batch Edit Tools")
        set_language("zh_CN")
        self.assertEqual(tr("menu.title"), "批量编辑工具")
        self.assertIn("已更新", tr("result.updated", action="已更新的笔记", updated=2))

    def test_chinese_locale_variants(self) -> None:
        for lang in ("zh_CN", "zh_TW", "zh-CN", "zh"):
            set_language(lang)
            self.assertEqual(tr("menu.title"), "批量编辑工具")

    def test_refresh_language_reads_profile_meta(self) -> None:
        import types
        import sys

        class FakeMw:
            pm = types.SimpleNamespace(meta={"defaultLang": "zh_CN"})

        fake_aqt = types.ModuleType("aqt")
        fake_aqt.mw = FakeMw()
        old = sys.modules.get("aqt")
        sys.modules["aqt"] = fake_aqt
        try:
            self.assertEqual(refresh_language(), "zh_CN")
            self.assertEqual(tr("menu.title"), "批量编辑工具")
        finally:
            if old is None:
                sys.modules.pop("aqt", None)
            else:
                sys.modules["aqt"] = old
            set_language(None)


if __name__ == "__main__":
    unittest.main()
