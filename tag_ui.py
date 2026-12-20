"""Batch Add Tag dialog."""

from __future__ import annotations

from pathlib import Path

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
    BatchDialog,
    choose_from_list,
    field_items,
    open_dialog,
    show_error,
    show_result,
    tag_items,
    tr,
)
from .logic import BatchEditError
from .task_runner import TaskRunner


class MainWindow(BatchDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("tag.window_title"))
        self.setMinimumWidth(520)
        self._file_path = ""

        self.select_tag_edit = QLineEdit(self)
        self.select_tag_edit.setPlaceholderText(tr("tag.ph_look_tag_optional"))
        self._select_tag_btn = QPushButton(tr("button.select_tag"), self)
        self._select_tag_btn.clicked.connect(self._pick_tag)

        self.field_name_edit = QLineEdit(self)
        self.field_name_edit.setPlaceholderText(tr("tag.ph_check_field"))
        self._select_field_btn = QPushButton(tr("button.select_field"), self)
        self._select_field_btn.clicked.connect(self._pick_field)

        self.file_label = QLabel(tr("tag.file_only_formats"), self)
        self._select_file_btn = QPushButton(tr("button.select_file"), self)
        self._select_file_btn.clicked.connect(self._pick_file)

        self.add_tag_edit = QLineEdit(self)
        self.add_tag_edit.setPlaceholderText(tr("tag.ph_add_tag"))
        self.add_tag_edit.setMaxLength(200)

        form = QFormLayout()
        row_tag = QHBoxLayout()
        row_tag.addWidget(self.select_tag_edit, 1)
        row_tag.addWidget(self._select_tag_btn)
        form.addRow(tr("label.select_tag"), row_tag)

        row_field = QHBoxLayout()
        row_field.addWidget(self.field_name_edit, 1)
        row_field.addWidget(self._select_field_btn)
        form.addRow(tr("label.field_name"), row_field)

        row_file = QHBoxLayout()
        row_file.addWidget(self.file_label, 1)
        row_file.addWidget(self._select_file_btn)
        form.addRow(tr("label.file_name"), row_file)

        form.addRow(tr("label.tag_to_add"), self.add_tag_edit)

        self._start_btn = QPushButton(tr("tag.btn_start"), self)
        self._start_btn.clicked.connect(self._start)
        help_label = QLabel(tr("common.help_html"), self)
        help_label.setOpenExternalLinks(True)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._start_btn)
        layout.addWidget(help_label)

    def _pick_tag(self) -> None:
        from aqt import mw

        chosen = choose_from_list(
            self, tr("picker.tags_title"), tr("picker.select_tag_label"), tag_items(mw),
            editable=True, placeholder=tr("tag.ph_look_tag_optional"),
        )
        if chosen is not None:
            self.select_tag_edit.setText(chosen)

    def _pick_field(self) -> None:
        from aqt import mw

        fields = field_items(mw, self.select_tag_edit.text().strip())
        chosen = choose_from_list(
            self, tr("picker.fields_title"), tr("picker.select_field_label"), fields,
            editable=True, placeholder=tr("picker.field_placeholder"),
        )
        if chosen is not None:
            self.field_name_edit.setText(chosen)

    def _pick_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("tag.file_dialog_title"),
            str(Path.home()),
            tr("tag.file_filter"),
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
            tr("tag.window_title"),
            tag_function.run_add_tags,
            {
                "select_tag_value": self.select_tag_edit.text(),
                "add_tag_value": self.add_tag_edit.text(),
                "field_name_value": self.field_name_edit.text(),
                "file_path_value": self._file_path,
            },
        )
        self._runner = runner
        self.set_running(True)

        def on_done(result) -> None:
            if self._runner is runner:
                self._runner = None
            self.set_running(False)
            show_result(self, result, tr("common.updated_notes"))

        def on_error(exc: Exception) -> None:
            if self._runner is runner:
                self._runner = None
            self.set_running(False)
            if isinstance(exc, BatchEditError):
                show_error(self, tr("dialog.wrong_title"), str(exc))
            else:
                show_error(
                    self, tr("dialog.error_title"),
                    tr("dialog.unexpected_error", error=exc),
                )

        runner.start(on_done, on_error)


def tag_start() -> None:
    open_dialog(MainWindow)
