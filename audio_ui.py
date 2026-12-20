"""Batch Add Audio dialog."""

from __future__ import annotations

from aqt.qt import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from . import audio_function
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
from .logic import DEFAULT_PREFIX, BatchEditError
from .task_runner import TaskRunner


class MainWindow(BatchDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("audio.window_title"))
        self.setMinimumWidth(560)

        self.select_tag_edit = QLineEdit(self)
        self.select_tag_edit.setPlaceholderText(tr("text.ph_look_tag_required"))
        self._select_tag_btn = QPushButton(tr("button.select_tag"), self)
        self._select_tag_btn.clicked.connect(self._pick_tag)

        self.find_field_edit = QLineEdit(self)
        self.find_field_edit.setPlaceholderText(tr("audio.ph_read_field"))
        self._find_field_btn = QPushButton(tr("button.select_field"), self)
        self._find_field_btn.clicked.connect(self._pick_find_field)

        self.save_field_edit = QLineEdit(self)
        self.save_field_edit.setPlaceholderText(tr("audio.ph_write_field"))
        self._save_field_btn = QPushButton(tr("button.select_field"), self)
        self._save_field_btn.clicked.connect(self._pick_save_field)

        self.prefix_edit = QLineEdit(self)
        self.prefix_edit.setPlaceholderText(DEFAULT_PREFIX)
        self.sound_type_edit = QLineEdit(self)
        self.sound_type_edit.setPlaceholderText(tr("audio.ph_sound_type"))
        self.api_edit = QLineEdit(self)
        self.api_edit.setPlaceholderText(tr("audio.ph_api"))
        self.sleep_edit = QLineEdit(self)
        self.sleep_edit.setPlaceholderText(tr("audio.ph_sleep"))

        form = QFormLayout()
        row_tag = QHBoxLayout()
        row_tag.addWidget(self.select_tag_edit, 1)
        row_tag.addWidget(self._select_tag_btn)
        form.addRow(tr("label.select_tag"), row_tag)

        row_find = QHBoxLayout()
        row_find.addWidget(self.find_field_edit, 1)
        row_find.addWidget(self._find_field_btn)
        form.addRow(tr("audio.label_read_field"), row_find)

        row_save = QHBoxLayout()
        row_save.addWidget(self.save_field_edit, 1)
        row_save.addWidget(self._save_field_btn)
        form.addRow(tr("audio.label_write_field"), row_save)

        form.addRow(tr("audio.label_prefix"), self.prefix_edit)
        form.addRow(tr("audio.label_sound_type"), self.sound_type_edit)
        form.addRow(tr("audio.label_api"), self.api_edit)
        form.addRow(tr("audio.label_sleep"), self.sleep_edit)

        self._start_btn = QPushButton(tr("audio.btn_start"), self)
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

    def _pick_field_into(self, target: QLineEdit) -> None:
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
            target.setText(chosen)

    def _pick_find_field(self) -> None:
        self._pick_field_into(self.find_field_edit)

    def _pick_save_field(self) -> None:
        self._pick_field_into(self.save_field_edit)

    def _start(self) -> None:
        if self._runner is not None:
            return
        tag = self.select_tag_edit.text().strip()
        if not tag:
            show_error(self, tr("dialog.warning_title"), tr("warn.tag_required"))
            return
        if not self.find_field_edit.text().strip():
            show_error(self, tr("dialog.warning_title"), tr("warn.read_field_required"))
            return
        if not self.save_field_edit.text().strip():
            show_error(self, tr("dialog.warning_title"), tr("warn.write_field_required"))
            return

        runner = TaskRunner(
            self,
            tr("audio.window_title"),
            audio_function.run_add_audio,
            {
                "select_tag_value": tag,
                "find_field_name": self.find_field_edit.text(),
                "save_field_name": self.save_field_edit.text(),
                "prefix_name": self.prefix_edit.text(),
                "emit_sound_type": self.sound_type_edit.text(),
                "audio_api": self.api_edit.text(),
                "sleep_time": self.sleep_edit.text(),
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


def audio_start() -> None:
    open_dialog(MainWindow)
