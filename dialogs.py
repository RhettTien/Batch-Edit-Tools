"""Shared Qt widgets for the Batch Edit Tools dialogs."""

from __future__ import annotations

from typing import Any, Iterable, List, Optional

from aqt.qt import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
    QVBoxLayout,
)

from .logic import BatchResult
from . import i18n


def tr(key: str, **kwargs: Any) -> str:
    return i18n.tr(key, **kwargs)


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
    ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
    cancel_button = buttons.button(QDialogButtonBox.StandardButton.Cancel)
    if ok_button is not None:
        ok_button.setText(tr("common.ok"))
    if cancel_button is not None:
        cancel_button.setText(tr("common.cancel"))
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return combo.currentText().strip()


def show_error(parent: Any, title: str, message: str) -> None:
    QMessageBox.warning(parent, title, message)


def show_result(parent: Any, result: BatchResult, action: str) -> None:
    QMessageBox.information(parent, tr("dialog.result_title"), result.format_message(action))


def tag_items(mw: Any) -> List[str]:
    try:
        return sorted(mw.col.tags.all())
    except Exception:
        return []


def field_items(mw: Any, tag: str = "") -> List[str]:
    """Return field names from all note types without searching notes.

    Reading ``col.models.all()`` avoids running one ``find_notes`` query per
    tag on the UI thread.  The result covers every note type and is sorted.
    """
    col = mw.col
    try:
        fields = set()
        for model in col.models.all() or []:
            for field in model.get("flds", []):
                name = field.get("name")
                if name:
                    fields.add(name)
        return sorted(fields)
    except Exception:
        return []


class BatchDialog(QDialog):
    """Base dialog that keeps itself alive while a batch task is running."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._runner: Any = None

    def set_running(self, running: bool) -> None:
        self._busy = bool(running)
        start_btn = getattr(self, "_start_btn", None)
        if start_btn is not None:
            start_btn.setEnabled(not running)

    def closeEvent(self, event: Any) -> None:
        if self._runner is not None:
            QMessageBox.information(
                self,
                tr("dialog.task_running_title"),
                tr("dialog.task_running_message"),
            )
            event.ignore()
            return
        super().closeEvent(event)

    def reject(self) -> None:
        # Esc is routed through reject() rather than closeEvent().
        if self._runner is not None:
            QMessageBox.information(
                self,
                tr("dialog.task_running_title"),
                tr("dialog.task_running_message"),
            )
            return
        super().reject()


def open_dialog(cls: type, parent: Any = None) -> Any:
    """Create or reuse a singleton dialog for ``cls`` on the Anki main window."""
    from aqt import mw

    key = f"{cls.__module__}.{cls.__qualname__}"
    registry = getattr(mw, "_batch_edit_dialogs", None)
    if registry is None:
        registry = {}
        mw._batch_edit_dialogs = registry

    dialog = registry.get(key)
    if dialog is not None:
        if getattr(dialog, "_finished", False):
            registry.pop(key, None)
            dialog = None
        else:
            try:
                dialog.show()
                dialog.raise_()
                dialog.activateWindow()
                return dialog
            except Exception:
                registry.pop(key, None)
                dialog = None

    dialog = cls(parent or mw.app.activeWindow() or mw)
    registry[key] = dialog
    dialog._finished = False  # type: ignore[attr-defined]

    def forget(_result: Any = None, _key: str = key, _dialog: Any = dialog) -> None:
        try:
            _dialog._finished = True  # type: ignore[attr-defined]
            registry.pop(_key, None)
            _dialog.deleteLater()
        except Exception:
            pass

    dialog.finished.connect(forget)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
    return dialog
