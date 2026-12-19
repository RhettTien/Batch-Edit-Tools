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
    choose_from_list,
    field_items,
    present_dialog,
    show_error,
    show_result,
    tag_items,
)
from .logic import DEFAULT_PREFIX, BatchEditError
from .task_runner import TaskRunner


class MainWindow(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Batch Add Audio")
        self.setMinimumWidth(560)
        self._runner = None

        self.select_tag_edit = QLineEdit(self)
        self.select_tag_edit.setPlaceholderText("Tag to look for (required)")
        self._select_tag_btn = QPushButton("Select Tag", self)
        self._select_tag_btn.clicked.connect(self._pick_tag)

        self.find_field_edit = QLineEdit(self)
        self.find_field_edit.setPlaceholderText("Field containing the word")
        self._find_field_btn = QPushButton("Select Field", self)
        self._find_field_btn.clicked.connect(self._pick_find_field)

        self.save_field_edit = QLineEdit(self)
        self.save_field_edit.setPlaceholderText("Field to write [sound:...] into")
        self._save_field_btn = QPushButton("Select Field", self)
        self._save_field_btn.clicked.connect(self._pick_save_field)

        self.prefix_edit = QLineEdit(self)
        self.prefix_edit.setPlaceholderText(DEFAULT_PREFIX)
        self.sound_type_edit = QLineEdit(self)
        self.sound_type_edit.setPlaceholderText("0: US, 1: UK (default 0)")
        self.api_edit = QLineEdit(self)
        self.api_edit.setPlaceholderText(
            "Audio API prefix or template with {word}/{type}"
        )
        self.sleep_edit = QLineEdit(self)
        self.sleep_edit.setPlaceholderText("Interval in ms (default 198)")

        form = QFormLayout()
        row_tag = QHBoxLayout()
        row_tag.addWidget(self.select_tag_edit, 1)
        row_tag.addWidget(self._select_tag_btn)
        form.addRow("Select Tag:", row_tag)

        row_find = QHBoxLayout()
        row_find.addWidget(self.find_field_edit, 1)
        row_find.addWidget(self._find_field_btn)
        form.addRow("Read Field:", row_find)

        row_save = QHBoxLayout()
        row_save.addWidget(self.save_field_edit, 1)
        row_save.addWidget(self._save_field_btn)
        form.addRow("Write Field:", row_save)

        form.addRow("Prefix Name:", self.prefix_edit)
        form.addRow("Sound Type:", self.sound_type_edit)
        form.addRow("Audio API:", self.api_edit)
        form.addRow("Sleep Time:", self.sleep_edit)

        self._start_btn = QPushButton("Batch Add Audio", self)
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

    def _pick_field_into(self, target: QLineEdit) -> None:
        from aqt import mw

        chosen = choose_from_list(
            self,
            "Fields",
            "Select a field",
            field_items(mw, self.select_tag_edit.text().strip()),
            editable=True,
            placeholder="Field name",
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
            show_error(self, "Warning", "Tag Name is required.")
            return
        if not self.find_field_edit.text().strip():
            show_error(self, "Warning", "The Field to read words from cannot be empty.")
            return
        if not self.save_field_edit.text().strip():
            show_error(self, "Warning", "Please select the field to write audio into.")
            return

        runner = TaskRunner(
            self,
            "Batch Add Audio",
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


def audio_start() -> None:
    from aqt import mw

    dialog = MainWindow(mw.app.activeWindow() or mw)
    present_dialog(dialog)
