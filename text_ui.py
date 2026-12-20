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
        self.setWindowTitle(tr("text.window_title"))
        self.setMinimumWidth(560)

        self.select_tag_edit = QLineEdit(self)
        self.select_tag_edit.setPlaceholderText(tr("text.ph_look_tag_required"))
        self._select_tag_btn = QPushButton(tr("button.select_tag"), self)
        self._select_tag_btn.clicked.connect(self._pick_tag)

        self.field_name_edit = QLineEdit(self)
        self.field_name_edit.setPlaceholderText(tr("text.ph_field_required"))
        self._select_field_btn = QPushButton(tr("button.select_field"), self)
        self._select_field_btn.clicked.connect(self._pick_field)

        self.was_replaced_text = QPlainTextEdit(self)
        self.was_replaced_text.setPlaceholderText(tr("text.ph_old"))
        self._clear_old_btn = QPushButton(tr("button.clear"), self)
        self._clear_old_btn.clicked.connect(lambda: self.was_replaced_text.clear())

        self.new_content_text = QPlainTextEdit(self)
        self.new_content_text.setPlaceholderText(tr("text.ph_new"))
        self._clear_new_btn = QPushButton(tr("button.clear"), self)
        self._clear_new_btn.clicked.connect(lambda: self.new_content_text.clear())

        self.is_html_checkbox = QCheckBox(tr("text.chk_html"), self)
        self.clear_field_checkbox = QCheckBox(tr("text.chk_clear"), self)

        form = QFormLayout()
        row_tag = QHBoxLayout()
        row_tag.addWidget(self.select_tag_edit, 1)
        row_tag.addWidget(self._select_tag_btn)
        form.addRow(tr("label.select_tag"), row_tag)

        row_field = QHBoxLayout()
        row_field.addWidget(self.field_name_edit, 1)
        row_field.addWidget(self._select_field_btn)
        form.addRow(tr("label.field_name"), row_field)

        row_old = QHBoxLayout()
        row_old.addWidget(self.was_replaced_text, 1)
        row_old.addWidget(self._clear_old_btn)
        form.addRow(tr("label.was_replaced"), row_old)

        row_new = QHBoxLayout()
        row_new.addWidget(self.new_content_text, 1)
        row_new.addWidget(self._clear_new_btn)
        form.addRow(tr("label.new_content"), row_new)

        form.addRow(self.is_html_checkbox)
        form.addRow(self.clear_field_checkbox)

        self._start_btn = QPushButton(tr("text.btn_start"), self)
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
            self, tr("picker.tags_title"), tr("picker.select_tag_label"), tag_items(mw)
        )
        if chosen is not None:
            self.select_tag_edit.setText(chosen)

    def _pick_field(self) -> None:
        from aqt import mw

        chosen = choose_from_list(
            self,
            tr("picker.fields_title"),
            tr("picker.select_field_label"),
            field_items(mw, self.select_tag_edit.text().strip()),
            editable=True,
            placeholder=tr("picker.field_placeholder"),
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
            show_error(self, tr("dialog.warning_title"), tr("warn.tag_required"))
            return
        if not field:
            show_error(self, tr("dialog.warning_title"), tr("warn.field_required"))
            return
        if not clear and old_text == "":
            show_error(self, tr("dialog.warning_title"), tr("warn.old_required"))
            return
        if clear:
            prompt = tr("text.confirm_clear", tag=tag, field=field)
        else:
            prompt = tr("text.confirm_replace", tag=tag, field=field)
        choice = QMessageBox.question(
            self,
            tr("dialog.confirm_title"),
            prompt,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if choice != QMessageBox.StandardButton.Yes:
            return

        runner = TaskRunner(
            self,
            tr("text.window_title"),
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


def text_start() -> None:
    open_dialog(MainWindow)
