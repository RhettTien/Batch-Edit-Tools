"""Batch replace or clear a field's content across matching notes."""

from __future__ import annotations

from typing import Any, Callable, Optional

from .anki_compat import UndoSession
from .i18n import tr
from .logic import BatchResult, ValidationError, compute_replacement, tag_search

# ``progress(done, total, current_item)`` returns False to stop early.
ProgressCallback = Callable[..., bool]


def run_replace_text(
    is_html: bool,
    select_tag_value: str,
    field_name_value: str,
    was_replace_content_value: str,
    replace_content_value: str,
    *,
    col: Any,
    clear: bool = False,
    progress: Optional[ProgressCallback] = None,
) -> BatchResult:
    """Replace literal text (or clear the field) in all notes with the tag.

    - Both the tag and field name are required; an empty tag never falls back
      to operating on the whole collection.
    - ``clear=True`` empties the field regardless of its previous content.
    - ``was_replace_content_value`` is matched literally, never as a regex.
    - Notes are processed once even when they have multiple cards, and the
      whole change set is one undo entry.
    """
    tag = (select_tag_value or "").strip()
    field_name = (field_name_value or "").strip()
    if not tag:
        raise ValidationError(key="error.tag_required_for_replace")
    if not field_name:
        raise ValidationError(key="error.field_required")
    if not clear and was_replace_content_value == "":
        raise ValidationError(key="error.old_text_empty")

    note_ids = list(col.find_notes(tag_search(tag)))
    result = BatchResult(total=len(note_ids))
    if not note_ids:
        return result

    undo = UndoSession(col, tr("undo.replace_text"))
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
                content = note[field_name]
                new_value, changed = compute_replacement(
                    content,
                    was_replace_content_value,
                    replace_content_value,
                    is_html=is_html,
                    clear=clear,
                )
                if not changed:
                    result.skipped += 1
                    continue
                note[field_name] = new_value
                undo.save(note)
                result.updated += 1
            except Exception as exc:
                result.skipped += 1
                result.failed.append(tr("failure.note", nid=note_id, error=exc))
    finally:
        result.changes = undo.finish()
    return result


def replace_text(
    is_html: bool,
    select_tag_value: str,
    field_name_value: str,
    was_replace_content_value: str,
    replace_content_value: str,
    *,
    clear: bool = False,
) -> BatchResult:
    """Compatibility wrapper using ``aqt.mw.col`` (blocking, main thread)."""
    from aqt import mw

    return run_replace_text(
        is_html,
        select_tag_value,
        field_name_value,
        was_replace_content_value,
        replace_content_value,
        col=mw.col,
        clear=clear,
    )
