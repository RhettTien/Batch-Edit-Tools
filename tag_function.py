"""Batch add tags to Anki notes based on a word list.

The public functions call into Anki's collection API and are intended to run
inside a ``CollectionOp`` background thread; no Qt UI code is used here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, List, Optional

from . import xlrd_local
from .anki_compat import UndoSession
from .i18n import tr
from .logic import (
    BatchResult,
    ValidationError,
    decode_text_bytes,
    dedupe_word_list,
    field_search,
    normalize_word_list_path,
    parse_text_word_list,
    read_word_list_from_spreadsheet,
    tag_search,
)

# ``progress(done, total, current_item)`` returns False to stop early.
ProgressCallback = Callable[..., bool]


def load_word_list(file_path: str) -> List[str]:
    """Load and deduplicate words from a .txt/.xls/.xlsx word list."""
    path = normalize_word_list_path(file_path)
    suffix = Path(path).suffix.lower()
    if suffix == ".txt":
        try:
            data = Path(path).read_bytes()
        except OSError as exc:
            raise ValidationError(key="error.read_word_list", error=exc) from exc
        words = parse_text_word_list(decode_text_bytes(data))
    else:
        workbook = None
        try:
            workbook = xlrd_local.open_workbook(path, verbosity=0)
            words = read_word_list_from_spreadsheet(workbook)
        except Exception as exc:
            raise ValidationError(key="error.parse_spreadsheet", error=exc) from exc
        finally:
            release = getattr(workbook, "release_resources", None)
            if callable(release):
                try:
                    release()
                except Exception:
                    pass
    return dedupe_word_list(words)


def matches_word_list(note: Any, field_name: str, word_set: set) -> bool:
    """Return True when the note's field is exactly one of the word-list words.

    Both branches (with and without a source tag) use this exact-match check
    so Anki's substring field search can never add the tag to a note whose
    field merely contains a listed word (for example ``car`` inside ``card``).
    """
    value = (note[field_name] or "").strip()
    return value in word_set


def run_add_tags(
    select_tag_value: str,
    add_tag_value: str,
    field_name_value: str,
    file_path_value: str,
    *,
    col: Any,
    progress: Optional[ProgressCallback] = None,
) -> BatchResult:
    """Add ``add_tag_value`` to notes whose field matches the word list.

    - Notes are processed once even when they have multiple cards.
    - Existing tags are not added again.
    - Every changed note is saved, and the whole change set is wrapped in a
      single custom undo entry.
    - Returning ``False`` from ``progress`` stops early; changes already made
      are still committed as one undo step.
    """
    tag = (select_tag_value or "").strip()
    add_tag = (add_tag_value or "").strip()
    field_name = (field_name_value or "").strip()
    if not field_name:
        raise ValidationError(key="error.field_name_empty")
    if not add_tag:
        raise ValidationError(key="error.add_tag_empty")

    words = load_word_list(file_path_value)
    if not words:
        raise ValidationError(key="error.word_list_empty")
    word_set = set(words)

    result = BatchResult()
    note_ids: List[int] = []
    if tag:
        note_ids = list(col.find_notes(tag_search(tag)))
    else:
        for word in words:
            try:
                note_ids.extend(col.find_notes(field_search(field_name, word)))
            except Exception as exc:
                result.failed.append(tr("failure.search", word=repr(word), error=exc))
        note_ids = list(dict.fromkeys(note_ids))

    result.total = len(note_ids)
    if not note_ids:
        return result

    undo = UndoSession(col, tr("undo.add_tags"))
    try:
        for index, note_id in enumerate(note_ids):
            if progress is not None and not progress(index, len(note_ids), str(note_id)):
                result.cancelled = True
                break
            try:
                note = col.get_note(note_id)
                if field_name not in note:
                    result.skipped += 1
                    result.failed.append(
                        tr("failure.note_missing_field", nid=note_id, field=field_name)
                    )
                    continue
                if not matches_word_list(note, field_name, word_set):
                    result.skipped += 1
                    continue
                if add_tag in note.tags:
                    result.skipped += 1
                    continue
                note.add_tag(add_tag)
                undo.save(note)
                result.updated += 1
            except Exception as exc:
                result.skipped += 1
                result.failed.append(tr("failure.note", nid=note_id, error=exc))
    finally:
        result.changes = undo.finish()
    return result


def add_tag(
    select_tag_value: str,
    add_tag_value: str,
    field_name_value: str,
    file_path_value: str,
) -> BatchResult:
    """Compatibility wrapper using ``aqt.mw.col`` (blocking, main thread)."""
    from aqt import mw

    return run_add_tags(
        select_tag_value,
        add_tag_value,
        field_name_value,
        file_path_value,
        col=mw.col,
    )
