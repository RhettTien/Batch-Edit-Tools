"""Anki-facing helpers shared by the batch edit functions."""

from __future__ import annotations

from typing import Any, List


def empty_changes(col: Any) -> Any:
    """Return an empty ``OpChanges`` without creating an undo entry."""
    try:
        from anki.collection import OpChanges  # type: ignore

        return OpChanges()
    except Exception:
        return col.update_notes([])


class UndoSession:
    """Collect note updates into a single Anki undo step.

    Changed notes are buffered and written in one ``col.update_notes()`` call,
    wrapped in one custom undo entry.  This avoids creating and merging an
    undo step per note, which breaks once more than 30 changes have been made.
    On Anki versions without custom undo support the notes are flushed one by
    one instead.
    """

    def __init__(self, col: Any, name: str) -> None:
        self.col = col
        self.name = name
        self._notes: List[Any] = []
        self._target: Any = None

    @property
    def supported(self) -> bool:
        return hasattr(self.col, "add_custom_undo_entry") and hasattr(
            self.col, "merge_undo_entries"
        )

    def save(self, note: Any) -> None:
        if self.supported and self._target is None:
            self._target = self.col.add_custom_undo_entry(self.name)
        self._notes.append(note)

    def finish(self) -> Any:
        notes = self._notes
        self._notes = []
        target = self._target
        self._target = None
        if not notes:
            return None
        if self.supported:
            try:
                if hasattr(self.col, "update_notes"):
                    self.col.update_notes(notes)
                else:
                    for note in notes:
                        self.col.update_note(note)
            finally:
                # Merge even when a write fails, so that no dangling custom
                # undo entry is left behind; the error still propagates.
                changes = self.col.merge_undo_entries(target)
            return changes
        for note in notes:
            note.flush()
        return None
