"""Tiny Chinese/English localization layer for Batch Edit Tools.

The active language follows Anki's profile setting (``defaultLang``).  All
user-visible strings live in the tables below; ``tr(key, **kwargs)`` returns
Chinese when the Anki language starts with ``zh`` and English otherwise.
The module has no import-time dependency on Anki or Qt so tests and pure
helpers keep working outside Anki.
"""

from __future__ import annotations

from typing import Any, Optional, Dict
import threading

_LANG: Optional[str] = None
_LOCK = threading.Lock()

# Sentinel for "English fallback" and table completeness.
_ZH: Dict[str, str] = {
    # Menu and shared controls
    "menu.title": "批量编辑工具",
    "menu.add_tags": "批量添加标签",
    "menu.replace_text": "批量替换文本",
    "menu.add_audio": "批量添加音频",
    "menu.help": "帮助",
    "common.help_html": (
        "如有疑问，请点击这里："
        "<a href='https://github.com/RhettTien/Batch-Edit-Tools'>GitHub</a> "
        "<a href='https://ankiweb.net/shared/info/1609139780'>AnkiWeb</a>"
    ),
    "common.ok": "确定",
    "common.cancel": "取消",
    "common.updated_notes": "已更新的笔记",
    # Pickers and dialogs
    "picker.tags_title": "标签",
    "picker.select_tag_label": "选择一个标签",
    "picker.fields_title": "字段",
    "picker.select_field_label": "选择一个字段",
    "picker.field_placeholder": "字段名",
    "dialog.result_title": "结果",
    "dialog.confirm_title": "确认",
    "dialog.warning_title": "警告",
    "dialog.wrong_title": "错误",
    "dialog.error_title": "错误",
    "dialog.unexpected_error": "意外错误：{error}",
    "dialog.task_running_title": "任务正在运行",
    "dialog.task_running_message": (
        "批量任务仍在运行。\n"
        "请等待其完成，或在 Anki 的进度窗口中取消。"
    ),
    # Batch Add Tag
    "tag.window_title": "批量添加标签",
    "tag.ph_look_tag_optional": "要查找的标签（可选）",
    "tag.ph_check_field": "要检查的字段名",
    "tag.file_only_formats": "仅支持 .txt .xls .xlsx",
    "tag.ph_add_tag": "要添加的标签",
    "tag.file_dialog_title": "选择词表文件",
    "tag.file_filter": "词表文件 (*.txt *.xls *.xlsx);;所有文件 (*)",
    "tag.btn_start": "批量添加标签",
    # Batch Replace Text
    "text.window_title": "批量替换文本",
    "text.ph_look_tag_required": "要查找的标签（必填）",
    "text.ph_field_required": "字段名（必填）",
    "text.ph_old": "要替换的文本",
    "text.ph_new": "新内容（HTML 或文本）",
    "text.chk_html": "作为 HTML 替换",
    "text.chk_clear": "清空整个字段",
    "text.btn_start": "批量替换",
    "text.confirm_clear": (
        "确定清空标签“{tag}”下所有笔记的“{field}”整个字段吗？\n"
        "此操作会修改匹配的笔记，可通过 Anki 的撤销菜单撤销。"
    ),
    "text.confirm_replace": (
        "确定替换标签“{tag}”下笔记的“{field}”字段文本吗？\n"
        "此操作会修改匹配的笔记，可通过 Anki 的撤销菜单撤销。"
    ),
    # Batch Add Audio
    "audio.window_title": "批量添加音频",
    "audio.ph_read_field": "包含单词的字段",
    "audio.ph_write_field": "写入 [sound:...] 的字段",
    "audio.ph_sound_type": "0：美式，1：英式（默认 0）",
    "audio.ph_api": "音频 API 前缀或包含 {word}/{type} 的模板",
    "audio.ph_sleep": "间隔毫秒数（默认 198）",
    "audio.label_read_field": "读取字段：",
    "audio.label_write_field": "写入字段：",
    "audio.label_prefix": "文件名前缀：",
    "audio.label_sound_type": "发音类型：",
    "audio.label_api": "音频 API：",
    "audio.label_sleep": "间隔时间：",
    "audio.btn_start": "批量添加音频",
    # Shared labels and buttons
    "label.select_tag": "选择标签：",
    "label.field_name": "字段名：",
    "label.file_name": "文件名：",
    "label.tag_to_add": "要添加的标签：",
    "label.was_replaced": "被替换的文本：",
    "label.new_content": "新内容：",
    "button.select_tag": "选择标签",
    "button.select_field": "选择字段",
    "button.select_file": "选择文件",
    "button.clear": "清空",
    # Warnings
    "warn.tag_required": "必须填写标签名。",
    "warn.field_required": "必须填写字段名。",
    "warn.old_required": "请输入要替换的文本。",
    "warn.read_field_required": "读取单词的字段不能为空。",
    "warn.write_field_required": "请选择写入音频的字段。",
    # Validation and runtime errors
    "error.word_list_required": "请选择词表文件。",
    "error.word_list_format": "不支持的文件格式：仅支持 .txt、.xls 和 .xlsx。",
    "error.field_empty": "字段名不能为空。",
    "error.tag_empty": "标签不能为空。",
    "error.old_text_empty": "请输入要替换的文本。",
    "error.audio_url_invalid": "音频 API 必须是 http(s) 地址。",
    "error.audio_template_malformed": "音频 API 模板格式错误：{error}",
    "error.audio_template_placeholders": "音频 API 模板仅支持 {word} 和 {type} 占位符。",
    "error.audio_template_format_spec": "音频 API 模板占位符不能使用格式说明或转换。",
    "error.sound_type": "发音类型必须是如 0 或 1 这样的简短值。",
    "error.sleep_number": "间隔时间必须是毫秒数。",
    "error.sleep_negative": "间隔时间不能为负数。",
    "error.empty_response": "来自 {url} 的空响应。",
    "error.expected_audio": "期望音频，但收到来自 {url} 的 {type}。",
    "error.not_audio": "来自 {url} 的响应不像是音频文件。",
    "error.read_word_list": "无法读取词表文件：{error}",
    "error.parse_spreadsheet": "无法解析表格词表：{error}",
    "error.field_name_empty": "字段名不能为空。",
    "error.add_tag_empty": "要添加的标签不能为空。",
    "error.word_list_empty": "词表为空。",
    "error.tag_required_for_replace": "必须填写标签名以限定受影响的笔记。",
    "error.field_required": "必须填写字段名。",
    "error.read_field_empty": "读取单词的字段不能为空。",
    "error.write_field_empty": "请选择写入音频的字段。",
    "error.http_status": "下载 {url} 时出现 HTTP {status}",
    "error.download_failed": "无法下载 {url}：{error}",
    "error.download_failed_short": "无法下载 {url}",
    "error.cancelled": "任务已取消。",
    "error.missing_field": "缺少字段 {field}",
    "error.empty_word_field": "单词字段为空",
    "error.not_single_word": "不是单个单词：{word}",
    "failure.note_missing_field": "笔记 {nid}：缺少字段 {field}",
    "failure.search": "搜索 {word}：{error}",
    "failure.note": "笔记 {nid}：{error}",
    "failure.label_note": "笔记 {nid}",
    "result.updated": "{action}：{updated}",
    "result.skipped": "已跳过笔记：{count}",
    "result.failed": "失败：{count}",
    "result.cancelled": "任务已取消；已完成的修改已保留。",
    "undo.add_tags": "批量添加标签",
    "undo.replace_text": "批量替换文本",
    "undo.add_audio": "批量添加音频",
}

_EN: Dict[str, str] = {
    "menu.title": "Batch Edit Tools",
    "menu.add_tags": "Batch Add Tag",
    "menu.replace_text": "Batch Replace Text",
    "menu.add_audio": "Batch Add Audio",
    "menu.help": "Help",
    "common.help_html": (
        "If you have any question, click here: "
        "<a href='https://github.com/RhettTien/Batch-Edit-Tools'>GitHub</a> "
        "<a href='https://ankiweb.net/shared/info/1609139780'>AnkiWeb</a>"
    ),
    "common.ok": "OK",
    "common.cancel": "Cancel",
    "common.updated_notes": "Updated notes",
    "picker.tags_title": "Tags",
    "picker.select_tag_label": "Select a tag",
    "picker.fields_title": "Fields",
    "picker.select_field_label": "Select a field",
    "picker.field_placeholder": "Field name",
    "dialog.result_title": "Result",
    "dialog.confirm_title": "Confirm",
    "dialog.warning_title": "Warning",
    "dialog.wrong_title": "Wrong!",
    "dialog.error_title": "Error",
    "dialog.unexpected_error": "Unexpected error: {error}",
    "dialog.task_running_title": "Task running",
    "dialog.task_running_message": (
        "A batch task is still running.\n"
        "Wait for it to finish or cancel it from Anki's progress window."
    ),
    "tag.window_title": "Batch Add Tag",
    "tag.ph_look_tag_optional": "Tag to look for (optional)",
    "tag.ph_check_field": "Field name to check",
    "tag.file_only_formats": "Only .txt .xls .xlsx",
    "tag.ph_add_tag": "Tag to add",
    "tag.file_dialog_title": "Select a word list file",
    "tag.file_filter": "Word lists (*.txt *.xls *.xlsx);;All files (*)",
    "tag.btn_start": "Batch Add Tags",
    "text.window_title": "Batch Replace Text",
    "text.ph_look_tag_required": "Tag to look for (required)",
    "text.ph_field_required": "Field name (required)",
    "text.ph_old": "Text to replace",
    "text.ph_new": "New content (HTML or text)",
    "text.chk_html": "Replace As HTML",
    "text.chk_clear": "Clear the whole field",
    "text.btn_start": "Batch Replace",
    "text.confirm_clear": (
        "Clear the whole '{field}' field for all notes tagged '{tag}'?\n"
        "This modifies matching notes and can be undone from Anki's undo menu."
    ),
    "text.confirm_replace": (
        "Replace text in the '{field}' field of notes tagged '{tag}'?\n"
        "This modifies matching notes and can be undone from Anki's undo menu."
    ),
    "audio.window_title": "Batch Add Audio",
    "audio.ph_read_field": "Field containing the word",
    "audio.ph_write_field": "Field to write [sound:...] into",
    "audio.ph_sound_type": "0: US, 1: UK (default 0)",
    "audio.ph_api": "Audio API prefix or template with {word}/{type}",
    "audio.ph_sleep": "Interval in ms (default 198)",
    "audio.label_read_field": "Read Field:",
    "audio.label_write_field": "Write Field:",
    "audio.label_prefix": "Prefix Name:",
    "audio.label_sound_type": "Sound Type:",
    "audio.label_api": "Audio API:",
    "audio.label_sleep": "Sleep Time:",
    "audio.btn_start": "Batch Add Audio",
    "label.select_tag": "Select Tag:",
    "label.field_name": "Field Name:",
    "label.file_name": "File Name:",
    "label.tag_to_add": "Tag to Add:",
    "label.was_replaced": "Was Replaced:",
    "label.new_content": "New Content:",
    "button.select_tag": "Select Tag",
    "button.select_field": "Select Field",
    "button.select_file": "Select File",
    "button.clear": "Clear",
    "warn.tag_required": "Tag Name is required.",
    "warn.field_required": "Field Name is required.",
    "warn.old_required": "Enter the text you want to replace.",
    "warn.read_field_required": "The Field to read words from cannot be empty.",
    "warn.write_field_required": "Please select the field to write audio into.",
    "error.word_list_required": "Please select a word list file.",
    "error.word_list_format": "Unsupported file format: only .txt, .xls and .xlsx are supported.",
    "error.field_empty": "Field name cannot be empty.",
    "error.tag_empty": "Tag cannot be empty.",
    "error.old_text_empty": "Enter the text you want to replace.",
    "error.audio_url_invalid": "Audio API must be an http(s) URL.",
    "error.audio_template_malformed": "Audio API template is malformed: {error}",
    "error.audio_template_placeholders": "Audio API template only supports {word} and {type} placeholders.",
    "error.audio_template_format_spec": "Audio API template placeholders cannot use format specs or conversions.",
    "error.sound_type": "Sound type must be a short value such as 0 or 1.",
    "error.sleep_number": "The sleep time must be a number of milliseconds.",
    "error.sleep_negative": "Sleep time cannot be negative.",
    "error.empty_response": "Empty response from {url}",
    "error.expected_audio": "Expected audio but received {type} from {url}",
    "error.not_audio": "Response from {url} does not look like an audio file.",
    "error.read_word_list": "Cannot read the word list file: {error}",
    "error.parse_spreadsheet": "Cannot parse the spreadsheet word list: {error}",
    "error.field_name_empty": "The Field Name cannot be empty.",
    "error.add_tag_empty": "The Tag to add cannot be empty.",
    "error.word_list_empty": "The word list is empty.",
    "error.tag_required_for_replace": "Tag Name is required to limit the affected notes.",
    "error.field_required": "Field Name is required.",
    "error.read_field_empty": "The Field to read words from cannot be empty.",
    "error.write_field_empty": "Please select the field to write audio into.",
    "error.http_status": "HTTP {status} while downloading {url}",
    "error.download_failed": "Cannot download {url}: {error}",
    "error.download_failed_short": "Cannot download {url}",
    "error.cancelled": "The task was cancelled.",
    "error.missing_field": "missing field {field}",
    "error.empty_word_field": "empty word field",
    "error.not_single_word": "not a single word: {word}",
    "failure.note_missing_field": "note {nid}: missing field {field}",
    "failure.search": "search {word}: {error}",
    "failure.note": "note {nid}: {error}",
    "failure.label_note": "note {nid}",
    "result.updated": "{action}: {updated}",
    "result.skipped": "Skipped notes: {count}",
    "result.failed": "Failed: {count}",
    "result.cancelled": "The task was cancelled; completed changes were kept.",
    "undo.add_tags": "Batch Add Tags",
    "undo.replace_text": "Batch Replace Text",
    "undo.add_audio": "Batch Add Audio",
}


def _detect_language() -> str:
    """Read Anki's configured UI language without requiring Qt."""
    try:
        from aqt import mw  # type: ignore

        meta = getattr(getattr(mw, "pm", None), "meta", None)
        if isinstance(meta, dict):
            for key in ("defaultLang", "lang"):
                value = meta.get(key)
                if value:
                    return str(value)
    except Exception:
        pass
    return "en"


def refresh_language() -> str:
    """Re-read the current language from Anki (call on the main thread)."""
    global _LANG
    detected = _detect_language()
    with _LOCK:
        _LANG = detected
    return detected


def current_language() -> str:
    """Return the cached language code, detecting it on first use."""
    global _LANG
    if _LANG is None:
        refresh_language()
    return _LANG or "en"


def set_language(lang: Optional[str]) -> None:
    """Force a language (mainly for tests); ``None`` re-enables detection."""
    global _LANG
    with _LOCK:
        _LANG = lang


def is_chinese(lang: str) -> bool:
    return str(lang or "").lower().startswith("zh")


def tr(key: str, **kwargs: Any) -> str:
    """Translate ``key`` and format ``kwargs`` if provided."""
    lang = current_language()
    table = _ZH if is_chinese(lang) else _EN
    template = table.get(key)
    if template is None:
        template = _EN.get(key, key)
    if kwargs:
        try:
            return template.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return template
    return template
