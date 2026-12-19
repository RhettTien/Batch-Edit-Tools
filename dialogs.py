"""Shared Qt widgets for the Batch Edit Tools dialogs."""

from __future__ import annotations

from typing import Any, Iterable, List, Optional

from aqt.qt import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QVBoxLayout,
)

from .logic import BatchResult, tag_search


def choose_from_list(
    parent: Any,
    title: str,
    label_text: str,
    items: Iterable[str],
    *,
    editable: bool = False,
    placeholder: str = "",
) -> Optional[str]:
    """Show a simple modal picker and return the chosen text or ``None``."""
    items = sorted({str(item) for item in items if str(item)})
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setMinimumWidth(360)
    layout = QVBoxLayout(dialog)
    label = QLabel(label_text, dialog)
    layout.addWidget(label)
    combo = QComboBox(dialog)
    if editable:
        combo.setEditable(True)
        if placeholder:
            combo.lineEdit().setPlaceholderText(placeholder)
    combo.addItems(items)
    layout.addWidget(combo)
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
        parent=dialog,
    )
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return combo.currentText().strip()


def show_error(parent: Any, title: str, message: str) -> None:
    from aqt.qt import QMessageBox

    QMessageBox.warning(parent, title, message)


def show_result(parent: Any, result: BatchResult, action: str) -> None:
    from aqt.qt import QMessageBox

    QMessageBox.information(parent, "Result", result.format_message(action))


def tag_items(mw: Any) -> List[str]:
    try:
        return sorted(mw.col.tags.all())
    except Exception:
        return []


def field_items(mw: Any, tag: str = "") -> List[str]:
    """Return field names for notes matching ``tag`` (or for all tags)."""
    col = mw.col
    try:
        if tag:
            note_ids = list(col.find_notes(tag_search(tag)))
            if note_ids:
                return sorted(set(col.field_names_for_note_ids([note_ids[0]])))
        fields = set()
        for tag_name in col.tags.all() or []:
            note_ids = list(col.find_notes(tag_search(tag_name)))
            if note_ids:
                fields.update(col.field_names_for_note_ids([note_ids[0]]))
        if not fields:
            # Fall back to the standard note type fields via models.
            for model in col.models.all():
                for field in model.get("flds", []):
                    name = field.get("name")
                    if name:
                        fields.add(name)
        return sorted(fields)
    except Exception:
        return []


def present_dialog(dialog: Any) -> None:
    """Show a modeless dialog and keep it alive on the Anki main window."""
    from aqt import mw

    previous = getattr(mw, "_batch_edit_dialog", None)
    if previous is not None:
        try:
            previous.close()
        except Exception:
            pass
    mw._batch_edit_dialog = dialog
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
