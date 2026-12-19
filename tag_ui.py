"""Batch Add Tag dialog."""

from __future__ import annotations

from aqt.qt import (
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from . import tag_function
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
        self.setWindowTitle("Batch Add Tag")
        self.setMinimumWidth(520)
        self._runner = None
        self._file_path = ""

        self.select_tag_edit = QLineEdit(self)
        self.select_tag_edit.setPlaceholderText("Tag to look for (optional)")
        self._select_tag_btn = QPushButton("Select Tag", self)
        self._select_tag_btn.clicked.connect(self._pick_tag)

        self.field_name_edit = QLineEdit(self)
        self.field_name_edit.setPlaceholderText("Field name to check")
        self._select_field_btn = QPushButton("Select Field", self)
        self._select_field_btn.clicked.connect(self._pick_field)

        self.file_label = QLabel("Only .txt .xls .xlsx", self)
        self._select_file_btn = QPushButton("Select File", self)
        self._select_file_btn.clicked.connect(self._pick_file)

        self.add_tag_edit = QLineEdit(self)
        self.add_tag_edit.setPlaceholderText("Tag to add")
        self.add_tag_edit.setMaxLength(200)

        form = QFormLayout()
        row_tag = QHBoxLayout()
        row_tag.addWidget(self.select_tag_edit, 1)
        row_tag.addWidget(self._select_tag_btn)
        form.addRow("Select Tag:", row_tag)

        row_field = QHBoxLayout()
        row_field.addWidget(self.field_name_edit, 1)
        row_field.addWidget(self._select_field_btn)
        form.addRow("Field Name:", row_field)

        row_file = QHBoxLayout()
        row_file.addWidget(self.file_label, 1)
        row_file.addWidget(self._select_file_btn)
        form.addRow("File Name:", row_file)

        form.addRow("Tag to Add:", self.add_tag_edit)

        self._start_btn = QPushButton("Batch Add Tags", self)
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

        chosen = choose_from_list(
            self, "Tags", "Select a tag", tag_items(mw), editable=True,
            placeholder="Tag to look for (optional)",
        )
        if chosen is not None:
            self.select_tag_edit.setText(chosen)

    def _pick_field(self) -> None:
        from aqt import mw

        fields = field_items(mw, self.select_tag_edit.text().strip())
        chosen = choose_from_list(
            self, "Fields", "Select a field", fields, editable=True,
            placeholder="Field name",
        )
        if chosen is not None:
            self.field_name_edit.setText(chosen)

    def _pick_file(self) -> None:
        from pathlib import Path

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select a word list file",
            str(Path.home()),
            "Word lists (*.txt *.xls *.xlsx);;All files (*)",
        )
        if not path:
            return
        self._file_path = path
        suffix = Path(path).suffix.lower()
        self.file_label.setText(Path(path).name)
        color = "green" if suffix in (".txt", ".xls", ".xlsx") else "red"
        self.file_label.setStyleSheet(f"QLabel{{color: {color};}}")

    def _start(self) -> None:
        if self._runner is not None:
            return
        runner = TaskRunner(
            self,
            "Batch Add Tags",
            tag_function.run_add_tags,
            {
                "select_tag_value": self.select_tag_edit.text(),
                "add_tag_value": self.add_tag_edit.text(),
                "field_name_value": self.field_name_edit.text(),
                "file_path_value": self._file_path,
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


def tag_start() -> None:
    from aqt import mw

    dialog = MainWindow(mw.app.activeWindow() or mw)
    present_dialog(dialog)
