"""Batch Replace Text dialog."""

from __future__ import annotations

from aqt.qt import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from . import text_function
from .dialogs import (
    choose_from_list,
    field_items,
    present_dialog,
    show_error,
    show_result,
    tag_items,
)
from .logic import BatchEditError
from .task_runner import TaskRunner


class MainWindow(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Batch Replace Text")
        self.setMinimumWidth(560)
        self._runner = None

        self.select_tag_edit = QLineEdit(self)
        self.select_tag_edit.setPlaceholderText("Tag to look for (required)")
        self._select_tag_btn = QPushButton("Select Tag", self)
        self._select_tag_btn.clicked.connect(self._pick_tag)

        self.field_name_edit = QLineEdit(self)
        self.field_name_edit.setPlaceholderText("Field name (required)")
        self._select_field_btn = QPushButton("Select Field", self)
        self._select_field_btn.clicked.connect(self._pick_field)

        self.was_replaced_text = QPlainTextEdit(self)
        self.was_replaced_text.setPlaceholderText("Text to replace")
        self._clear_old_btn = QPushButton("Clear", self)
        self._clear_old_btn.clicked.connect(lambda: self.was_replaced_text.clear())

        self.new_content_text = QPlainTextEdit(self)
        self.new_content_text.setPlaceholderText("New content (HTML or text)")
        self._clear_new_btn = QPushButton("Clear", self)
        self._clear_new_btn.clicked.connect(lambda: self.new_content_text.clear())

        self.is_html_checkbox = QCheckBox("Replace As HTML", self)
        self.clear_field_checkbox = QCheckBox("Clear the whole field", self)

        form = QFormLayout()
        row_tag = QHBoxLayout()
        row_tag.addWidget(self.select_tag_edit, 1)
        row_tag.addWidget(self._select_tag_btn)
        form.addRow("Select Tag:", row_tag)

        row_field = QHBoxLayout()
        row_field.addWidget(self.field_name_edit, 1)
        row_field.addWidget(self._select_field_btn)
        form.addRow("Field Name:", row_field)

        row_old = QHBoxLayout()
        row_old.addWidget(self.was_replaced_text, 1)
        row_old.addWidget(self._clear_old_btn)
        form.addRow("Was Replaced:", row_old)

        row_new = QHBoxLayout()
        row_new.addWidget(self.new_content_text, 1)
        row_new.addWidget(self._clear_new_btn)
        form.addRow("New Content:", row_new)

        form.addRow(self.is_html_checkbox)
        form.addRow(self.clear_field_checkbox)

        self._start_btn = QPushButton("Batch Replace", self)
        self._start_btn.clicked.connect(self._start)
        help_label = QLabel(
            "If you have any question, click here: "
            "<a href='https://github.com/RhettTien/Batch-Edit-Tools'>GitHub</a> "
            "<a href='https://ankiweb.net/shared/info/1609139780'>AnkiWeb</a>",
            self,
        )
        help_label.setOpenExternalLinks(True)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._start_btn)
        layout.addWidget(help_label)

    def _pick_tag(self) -> None:
        from aqt import mw

        chosen = choose_from_list(self, "Tags", "Select a tag", tag_items(mw))
        if chosen is not None:
            self.select_tag_edit.setText(chosen)

    def _pick_field(self) -> None:
        from aqt import mw

        chosen = choose_from_list(
            self, "Fields", "Select a field",
            field_items(mw, self.select_tag_edit.text().strip()),
            editable=True, placeholder="Field name",
        )
        if chosen is not None:
            self.field_name_edit.setText(chosen)

    def _start(self) -> None:
        if self._runner is not None:
            return
        tag = self.select_tag_edit.text().strip()
        field = self.field_name_edit.text().strip()
        old_text = self.was_replaced_text.toPlainText()
        clear = self.clear_field_checkbox.isChecked()
        if not tag:
            show_error(self, "Warning", "Tag Name is required.")
            return
        if not field:
            show_error(self, "Warning", "Field Name is required.")
            return
        if not clear and old_text == "":
            show_error(self, "Warning", "Enter the text you want to replace.")
            return
        if clear:
            prompt = (
                f"Clear the whole '{field}' field for all notes tagged '{tag}'?\n"
                "This modifies matching notes and can be undone from Anki's undo menu."
            )
        else:
            prompt = (
                f"Replace text in the '{field}' field of notes tagged '{tag}'?\n"
                "This modifies matching notes and can be undone from Anki's undo menu."
            )
        choice = QMessageBox.question(
            self,
            "Confirm",
            prompt,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if choice != QMessageBox.StandardButton.Yes:
            return

        runner = TaskRunner(
            self,
            "Batch Replace Text",
            text_function.run_replace_text,
            {
                "is_html": self.is_html_checkbox.isChecked(),
                "select_tag_value": tag,
                "field_name_value": field,
                "was_replace_content_value": old_text,
                "replace_content_value": self.new_content_text.toPlainText(),
                "clear": clear,
            },
        )
        self._runner = runner
        self._start_btn.setEnabled(False)

        def on_done(result) -> None:
            if self._runner is runner:
                self._runner = None
            self._start_btn.setEnabled(True)
            show_result(self, result, "Updated notes")

        def on_error(exc: Exception) -> None:
            if self._runner is runner:
                self._runner = None
            self._start_btn.setEnabled(True)
            if isinstance(exc, BatchEditError):
                show_error(self, "Wrong!", str(exc))
            else:
                show_error(self, "Error", f"Unexpected error: {exc}")

        runner.start(on_done, on_error)


def text_start() -> None:
    from aqt import mw

    dialog = MainWindow(mw.app.activeWindow() or mw)
    present_dialog(dialog)
