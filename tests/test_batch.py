"""Tests for the batch task functions using in-memory fake collections."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_package() -> types.ModuleType:
    name = "bet_addon"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(
        name,
        str(ROOT / "__init__.py"),
        submodule_search_locations=[str(ROOT)],
    )
    module = importlib.util.module_from_spec(spec)
    module.__package__ = name
    sys.modules[name] = module
    # Stub aqt so importing the UI modules is not required for logic tests.
    aqt = types.ModuleType("aqt")
    aqt.__getattr__ = lambda attr: types.SimpleNamespace()  # type: ignore[attr-defined]
    sys.modules.setdefault("aqt", aqt)
    return module


load_package()

from bet_addon import (  # noqa: E402
    audio_function,
    tag_function,
    text_function,
)


class FakeNote:
    def __init__(self, nid: int, fields: dict, tags=None) -> None:
        self.id = nid
        self._fields = dict(fields)
        self.tags = list(tags or [])
        self.saved = 0

    def __contains__(self, key: str) -> bool:
        return key in self._fields

    def __getitem__(self, key: str) -> str:
        if key not in self._fields:
            raise KeyError(key)
        return self._fields[key]

    def __setitem__(self, key: str, value: str) -> None:
        if key not in self._fields:
            raise KeyError(key)
        self._fields[key] = value

    def add_tag(self, tag: str) -> None:
        if tag not in self.tags:
            self.tags.append(tag)


class FakeMedia:
    def __init__(self) -> None:
        self.files = {}

    def have(self, filename: str) -> bool:
        return filename in self.files

    def write_data(self, filename: str, data: bytes) -> str:
        self.files[filename] = data
        return filename


class FakeCol:
    def __init__(self, notes) -> None:
        self.notes = {note.id: note for note in notes}
        self.media = FakeMedia()
        self.undo_entries = []
        self.undo_merged = 0
        self.updates = 0
        self._target_counter = 0

    def find_notes(self, query: str):
        result = []
        for nid, note in self.notes.items():
            if query.startswith("tag:"):
                tag = query[4:].strip('"')
                if tag in note.tags:
                    result.append(nid)
            elif ":" in query:
                field, _, value = query.partition(":")
                field = field.strip('"')
                value = value.strip('"')
                if note[field] == value:
                    result.append(nid)
        return result

    def find_cards(self, query: str):
        return self.find_notes(query)

    def get_note(self, nid: int):
        return self.notes[nid]

    def get_card(self, cid: int):
        raise AssertionError("should not be called")

    def add_custom_undo_entry(self, name: str) -> int:
        self._target_counter += 1
        self.undo_entries.append(name)
        return self._target_counter

    def merge_undo_entries(self, target: int):
        self.undo_merged += 1
        return {"merged": target}

    def update_note(self, note) -> None:
        self.updates += 1
        note.saved += 1

    def update_notes(self, notes) -> None:
        for note in notes:
            self.update_note(note)
        return {"updated_notes": len(notes)}

    def field_names_for_note_ids(self, nids):
        return []

    @property
    def tags(self):
        return types.SimpleNamespace(all=lambda: [])


class TagBatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.word_file = Path(self.tmp.name) / "words.txt"
        self.word_file.write_text("apple\nbanana\n\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_adds_tag_once_per_note_and_skips_existing(self) -> None:
        col = FakeCol([
            FakeNote(1, {"Word": "apple"}, tags=["marked"]),
            FakeNote(2, {"Word": "banana"}, tags=["marked"]),
            FakeNote(3, {"Word": "banana"}, tags=["marked", "Known"]),
            FakeNote(4, {"Word": "cherry"}, tags=["marked"]),
        ])
        result = tag_function.run_add_tags(
            "marked", "Known", "Word", str(self.word_file), col=col
        )
        self.assertEqual(result.updated, 2)
        self.assertEqual(result.skipped, 2)
        self.assertEqual(col.notes[1].tags, ["marked", "Known"])
        self.assertEqual(col.notes[2].tags, ["marked", "Known"])
        self.assertEqual(col.notes[3].tags, ["marked", "Known"])
        self.assertEqual(col.undo_entries, ["Batch Add Tags"])
        self.assertEqual(col.updates, 2)

    def test_empty_tag_searches_by_word(self) -> None:
        col = FakeCol([
            FakeNote(1, {"Word": "apple"}, tags=[]),
            FakeNote(2, {"Word": "banana"}, tags=[]),
            FakeNote(3, {"Word": "cherry"}, tags=[]),
        ])
        result = tag_function.run_add_tags(
            "", "Known", "Word", str(self.word_file), col=col
        )
        self.assertEqual(result.updated, 2)

    def test_exact_match_skips_substrings_without_tag(self) -> None:
        class SubstringCol(FakeCol):
            def find_notes(self, query: str):
                # Simulate Anki's substring field search matching "card"
                # for word "car".
                hits = super().find_notes(query)
                if query == "Word:car":
                    hits.extend(
                        nid for nid, note in self.notes.items()
                        if note["Word"] == "card"
                    )
                return hits

        col = SubstringCol([
            FakeNote(1, {"Word": "car"}, tags=[]),
            FakeNote(2, {"Word": "card"}, tags=[]),
        ])
        words = Path(self.tmp.name) / "cars.txt"
        words.write_text("car\n", encoding="utf-8")
        result = tag_function.run_add_tags(
            "", "Known", "Word", str(words), col=col
        )
        self.assertEqual(result.updated, 1)
        self.assertEqual(col.notes[1].tags, ["Known"])
        self.assertEqual(col.notes[2].tags, [])

    def test_exact_match_skips_substrings_with_tag(self) -> None:
        col = FakeCol([
            FakeNote(1, {"Word": "car"}, tags=["marked"]),
            FakeNote(2, {"Word": "card"}, tags=["marked"]),
        ])
        words = Path(self.tmp.name) / "car2.txt"
        words.write_text("car\n", encoding="utf-8")
        result = tag_function.run_add_tags(
            "marked", "Known", "Word", str(words), col=col
        )
        self.assertEqual(result.updated, 1)
        self.assertEqual(col.notes[1].tags, ["marked", "Known"])
        self.assertEqual(col.notes[2].tags, ["marked"])

    def test_cancel_keeps_changes_as_one_step(self) -> None:
        col = FakeCol([
            FakeNote(1, {"Word": "apple"}, tags=["marked"]),
            FakeNote(2, {"Word": "banana"}, tags=["marked"]),
        ])

        def progress(done, total, item=""):
            return done < 1

        result = tag_function.run_add_tags(
            "marked", "Known", "Word", str(self.word_file), col=col, progress=progress
        )
        self.assertTrue(result.cancelled)
        self.assertEqual(result.updated, 1)
        self.assertEqual(len(col.undo_entries), 1)
        self.assertEqual(col.undo_merged, 1)

    def test_bad_extension_rejected(self) -> None:
        bad = Path(self.tmp.name) / "words.csv"
        bad.write_text("x", encoding="utf-8")
        col = FakeCol([])
        with self.assertRaises(tag_function.ValidationError):
            tag_function.run_add_tags("t", "x", "Word", str(bad), col=col)

    def test_empty_word_list_rejected(self) -> None:
        empty = Path(self.tmp.name) / "empty.txt"
        empty.write_text("\n\n", encoding="utf-8")
        col = FakeCol([])
        with self.assertRaises(tag_function.ValidationError):
            tag_function.run_add_tags("t", "x", "Word", str(empty), col=col)


class TextBatchTests(unittest.TestCase):
    def test_replace_plain_text(self) -> None:
        col = FakeCol([
            FakeNote(1, {"Text": "I like cats"}, tags=["t"]),
            FakeNote(2, {"Text": "no match"}, tags=["t"]),
        ])
        result = text_function.run_replace_text(
            False, "t", "Text", "cats", "dogs", col=col
        )
        self.assertEqual(result.updated, 1)
        self.assertEqual(col.notes[1]["Text"], "I like dogs")
        self.assertEqual(col.undo_entries, ["Batch Replace Text"])

    def test_clear_mode(self) -> None:
        col = FakeCol([FakeNote(1, {"Text": "abc"}, tags=["t"])])
        result = text_function.run_replace_text(
            False, "t", "Text", "", "", col=col, clear=True
        )
        self.assertEqual(result.updated, 1)
        self.assertEqual(col.notes[1]["Text"], "")

    def test_requires_tag_and_field(self) -> None:
        col = FakeCol([])
        with self.assertRaises(text_function.ValidationError):
            text_function.run_replace_text(False, "", "Text", "a", "b", col=col)
        with self.assertRaises(text_function.ValidationError):
            text_function.run_replace_text(False, "t", "", "a", "b", col=col)

    def test_missing_field_skips_without_aborting(self) -> None:
        col = FakeCol([
            FakeNote(1, {"Text": "abc"}, tags=["t"]),
            FakeNote(2, {"Other": "abc"}, tags=["t"]),
        ])
        result = text_function.run_replace_text(
            False, "t", "Text", "a", "b", col=col
        )
        self.assertEqual(result.updated, 1)
        self.assertEqual(result.failed, ["note 2: missing field Text"])


class FakeResponse:
    def __init__(self, content: bytes, content_type: str = "audio/mpeg", status: int = 200) -> None:
        self.content = content
        self.headers = {"Content-Type": content_type}
        self.status_code = status


class FakeSession:
    def __init__(self, responses) -> None:
        self.responses = responses
        self.urls = []

    def get(self, url, timeout=None, headers=None):
        self.urls.append(url)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def close(self) -> None:
        pass


class AudioBatchTests(unittest.TestCase):
    def _col(self):
        return FakeCol([
            FakeNote(1, {"Word": "apple", "Audio": ""}, tags=["a"]),
            FakeNote(2, {"Word": "two words", "Audio": ""}, tags=["a"]),
            FakeNote(3, {"Word": "banana", "Audio": ""}, tags=["a"]),
        ])

    def test_batch_continues_past_failures(self) -> None:
        col = self._col()
        session = FakeSession([
            FakeResponse(b"ID3\x04" + b"0" * 200),
            FakeResponse(b"ID3\x04" + b"1" * 200),
        ])
        result = audio_function.run_add_audio(
            "a", "Word", "Audio", "", "", "", "", col=col, session=session
        )
        self.assertEqual(result.updated, 2)
        self.assertEqual(result.skipped, 1)
        self.assertEqual(len(session.urls), 2)
        self.assertIn("apple", col.notes[1]["Audio"])
        self.assertEqual(col.notes[2]["Audio"], "")
        self.assertEqual(col.undo_entries, ["Batch Add Audio"])

    def test_http_error_is_recorded_and_continues(self) -> None:
        col = self._col()
        session = FakeSession([
            FakeResponse(b"", status=500),
            FakeResponse(b"ID3\x04" + b"1" * 200),
        ])
        result = audio_function.run_add_audio(
            "a", "Word", "Audio", "", "", "", "", col=col, session=session
        )
        self.assertEqual(result.updated, 1)
        self.assertEqual(result.skipped, 2)
        self.assertTrue(any("HTTP 500" in item for item in result.failed))

    def test_existing_media_is_reused(self) -> None:
        col = self._col()
        col.media.files["ODH_youdao_encn_apple_0.mp3"] = b"ID3"
        session = FakeSession([FakeResponse(b"ID3\x04" + b"2" * 200)])
        result = audio_function.run_add_audio(
            "a", "Word", "Audio", "ODH_youdao_encn_", "", "", "", col=col, session=session
        )
        self.assertEqual(result.updated, 2)
        self.assertEqual(
            session.urls, ["https://dict.youdao.com/dictvoice?audio=banana&type=0"]
        )

    def test_cancel_stops_download_loop_and_keeps_single_undo_step(self) -> None:
        col = self._col()
        calls = {"n": 0}

        def cancel_check() -> bool:
            calls["n"] += 1
            # Allow the first note (loop check + pre/post download checks)
            # to finish, then cancel before the next note starts.
            return calls["n"] > 3

        session = FakeSession([
            FakeResponse(b"ID3\x04" + b"0" * 200),
        ])
        result = audio_function.run_add_audio(
            "a", "Word", "Audio", "", "", "", "",
            col=col, session=session, cancel_check=cancel_check,
        )
        self.assertTrue(result.cancelled)
        self.assertEqual(result.updated, 1)
        self.assertEqual(len(session.urls), 1)
        self.assertEqual(col.undo_entries, ["Batch Add Audio"])


class TaskRunnerEntryTests(unittest.TestCase):
    def test_run_batch_task_registers_before_start_and_returns_runner(self) -> None:
        from bet_addon import task_runner

        events = []

        class FakeRunner:
            def __init__(self, parent, label, func, kwargs) -> None:
                events.append("init")

            def start(self, on_done, on_error) -> None:
                events.append("start")
                on_error(RuntimeError("boom"))

        original = task_runner.TaskRunner
        task_runner.TaskRunner = FakeRunner
        self.addCleanup(setattr, task_runner, "TaskRunner", original)
        runner = task_runner.run_batch_task(
            None,
            "label",
            lambda: None,
            {},
            on_done=lambda result: events.append("done"),
            on_error=lambda exc: events.append("error"),
            on_created=lambda created: events.append("created"),
        )
        self.assertIsInstance(runner, FakeRunner)
        self.assertEqual(events, ["init", "created", "start", "error"])


if __name__ == "__main__":
    unittest.main()
