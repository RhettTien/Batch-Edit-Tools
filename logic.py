"""Pure-Python helpers shared by the batch edit tools.

This module intentionally does not import Anki, Qt or requests so it can be
unit-tested outside of Anki.
"""

from __future__ import annotations

import hashlib
import html
import re
import string
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple
from urllib.parse import quote, urlparse

try:
    from .i18n import tr
except ImportError:  # allow ``import logic`` as a top-level test module
    from i18n import tr

WORD_LIST_SUFFIXES = (".txt", ".xls", ".xlsx")

DEFAULT_PREFIX = "ODH_youdao_encn_"
DEFAULT_SOUND_TYPE = "0"
DEFAULT_SLEEP_MS = 198
DEFAULT_AUDIO_API = "https://dict.youdao.com/dictvoice?audio="

# Characters that are not allowed in generated media file names.
ILLEGAL_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

AUDIO_EXTENSIONS = (".mp3", ".ogg", ".wav", ".flac", ".m4a")


class BatchEditError(Exception):
    """Base exception for validation and batch-task errors."""


class ValidationError(BatchEditError):
    """User input or file content failed validation.

    Can carry an i18n key and parameters so the message is rendered in the
    current UI language when displayed; plain messages are kept as-is.
    """

    def __init__(self, message: str = "", *, key: Optional[str] = None, **params: Any) -> None:
        self.key = key
        self.params = params
        super().__init__(message)

    def __str__(self) -> str:
        if self.key:
            return tr(self.key, **self.params)
        return self.args[0] if self.args else ""


class BatchCancelled(BatchEditError):
    """The user cancelled a running batch task."""


@dataclass
class BatchResult:
    """Outcome of a batch task, independent from the UI layer."""

    updated: int = 0
    skipped: int = 0
    total: int = 0
    cancelled: bool = False
    failed: List[str] = field(default_factory=list)
    changes: object = field(default=None, repr=False)

    def format_message(self, action: Optional[str] = None) -> str:
        if action is None:
            action = tr("common.updated_notes")
        lines = [tr("result.updated", action=action, updated=self.updated)]
        if self.skipped:
            lines.append(tr("result.skipped", count=self.skipped))
        if self.failed:
            lines.append(tr("result.failed", count=len(self.failed)))
            lines.append(summarize_failures(self.failed))
        if self.cancelled:
            lines.append(tr("result.cancelled"))
        return "\r\n".join(lines)


def normalize_word_list_path(path: str) -> str:
    """Return a validated word-list path with a case-insensitive suffix check."""
    path = (path or "").strip().strip('"')
    if not path:
        raise ValidationError(key="error.word_list_required")
    suffix = Path(path).suffix.lower()
    if suffix not in WORD_LIST_SUFFIXES:
        raise ValidationError(key="error.word_list_format")
    return path


def decode_text_bytes(data: bytes) -> str:
    """Decode a text word list, accepting BOMs, UTF-8, UTF-16 and GB18030."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig")
    for encoding in ("utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def parse_text_word_list(text: str) -> List[str]:
    """Parse a text word list, dropping blank lines and UTF-8 BOM."""
    if text.startswith("\ufeff"):
        text = text[1:]
    words = []
    for line in text.splitlines():
        word = line.strip()
        if word:
            words.append(word)
    return words


def cell_to_word(value: object) -> str:
    """Convert an Excel cell value to a word string.

    Integers stored as floats are rendered without a trailing ``.0``.
    Empty cells return an empty string instead of raising.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value)
    return str(value).strip()


def read_word_list_from_spreadsheet(workbook: object) -> List[str]:
    """Read the first column of the first sheet of an xlrd workbook."""
    sheet = workbook.sheet_by_index(0)
    words = []
    for row_index in range(sheet.nrows):
        row = sheet.row_values(row_index)
        if not row:
            continue
        word = cell_to_word(row[0])
        if word:
            words.append(word)
    return words


def dedupe_word_list(words: Iterable[str]) -> List[str]:
    """Return words in a stable order without duplicates."""
    seen = set()
    result = []
    for word in words:
        if word not in seen:
            seen.add(word)
            result.append(word)
    return result


def _escape_chars(text: str, *, include_colon: bool = True) -> str:
    """Backslash-escape characters Anki's search parser treats specially.

    Anki rejects backslash escapes in front of characters other than
    ``\\ " : * _ ( ) -``, so only that set is ever escaped.
    """
    specials = '\\"*_()-' + (":" if include_colon else "")
    out = []
    for index, ch in enumerate(text):
        if ch in specials or (ch == "-" and index == 0):
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)


def escape_search_term(text: str) -> str:
    """Escape a literal value for use inside an Anki search term.

    Values containing whitespace are wrapped in double quotes (spaces and
    ``and``/``or`` are only literal inside a quoted term).
    """
    if text == "":
        return ""
    value = _escape_chars(text)
    if any(ch.isspace() for ch in text):
        # Quotes are already backslash-escaped by _escape_chars, which is
        # exactly what Anki's quoted-term parser expects.
        return '"' + value + '"'
    return value


def is_plain_identifier(text: str) -> bool:
    return bool(text) and all(ch.isalnum() or ch == "_" for ch in text)


def field_search(field_name: str, text: str) -> str:
    """Build an Anki ``Field:value`` search expression."""
    field_name = (field_name or "").strip()
    if not field_name:
        raise ValidationError(key="error.field_empty")
    if is_plain_identifier(field_name):
        return field_name + ":" + escape_search_term(text)
    # Field names with spaces or parser characters cannot be used as an
    # unquoted key.  Quote the entire ``Field:value`` term instead: Anki
    # parses the quoted text, unescapes it, then splits on the first colon.
    name = _escape_chars(field_name)
    value = _escape_chars(text, include_colon=False)
    return '"' + name + ":" + value + '"'


def tag_search(tag: str) -> str:
    """Build an Anki ``tag:`` search expression."""
    tag = (tag or "").strip()
    if not tag:
        raise ValidationError(key="error.tag_empty")
    return "tag:" + escape_search_term(tag)


def compute_replacement(
    content: str,
    old_text: str,
    new_text: str,
    *,
    is_html: bool,
    clear: bool,
) -> Tuple[str, bool]:
    """Compute the new field content for one value.

    Returns ``(new_value, changed)``.  ``old_text`` is matched literally.
    In plain-text mode the replacement is HTML-escaped and newlines become
    ``<br>`` so multi-line text renders correctly in a card field.  In HTML
    mode the replacement is used verbatim.
    """
    if clear:
        return "", content != ""
    if old_text == "":
        raise ValidationError(key="error.old_text_empty")
    if old_text not in content:
        return content, False
    if is_html:
        replacement = new_text.replace("\r\n", "\n")
    else:
        replacement = html.escape(new_text.replace("\r\n", "\n"), quote=False)
        replacement = replacement.replace("\n", "<br>")
    new_value = content.replace(old_text, replacement)
    return new_value, new_value != content


def sanitize_media_component(value: str, *, fallback: str = "") -> str:
    """Clean one component of a generated media file name.

    Path separators, control characters and characters illegal on Windows are
    replaced with underscores.  Leading/trailing dots and spaces are removed
    to avoid hidden files and Windows path quirks.
    """
    value = (value or "").strip()
    if not value:
        return fallback
    cleaned = ILLEGAL_FILENAME_CHARS.sub("_", value)
    cleaned = cleaned.replace("..", "_")
    cleaned = cleaned.strip(" .")
    return cleaned or fallback


def build_audio_stem(word: str, prefix: str, sound_type: str) -> str:
    """Build a safe media file name stem (without extension)."""
    prefix = sanitize_media_component(prefix, fallback=DEFAULT_PREFIX)
    word_part = sanitize_media_component(word, fallback="audio")
    sound_part = sanitize_media_component(str(sound_type), fallback=DEFAULT_SOUND_TYPE)
    word_part = word_part[:80]
    stem = f"{prefix}{word_part}_{sound_part}"
    if len(stem) > 170:
        digest = hashlib.sha1(stem.encode("utf-8")).hexdigest()[:10]
        available = max(1, 170 - len(prefix) - len(sound_part) - 13)
        word_part = word_part[:available]
        stem = f"{prefix}{word_part}_{sound_part}_{digest}"
    return stem


def build_audio_filename(
    word: str, prefix: str, sound_type: str, ext: str = ".mp3"
) -> str:
    """Build a safe audio media file name with the given extension."""
    ext = (ext or ".mp3").lower()
    if ext not in AUDIO_EXTENSIONS:
        ext = ".mp3"
    return build_audio_stem(word, prefix, sound_type) + ext


def build_audio_url(api_base: str, word: str, sound_type: str) -> str:
    """Build the audio URL for both legacy-prefix and template APIs.

    - If ``api_base`` contains ``{word}`` or ``{type}`` placeholders, they are
      substituted with URL-encoded values.
    - Otherwise ``api_base`` is used as a prefix and the encoded word is
      appended, followed by ``type=`` if the base does not already carry it.
      The legacy spurious ``%7D`` fragment before ``&type=`` is removed.
    """
    api_base = (api_base or "").strip() or DEFAULT_AUDIO_API
    encoded_word = quote(word, safe="")
    encoded_type = quote(str(sound_type), safe="")
    if "{word}" in api_base or "{type}" in api_base:
        return api_base.format(word=encoded_word, type=encoded_type)
    base = api_base.replace("%7D&type=", "&type=").replace("%7d&type=", "&type=")
    if base.endswith(("%7D", "%7d")):
        base = base[:-3]
    separator = "&" if "?" in base else "?"
    return base + encoded_word + separator + "type=" + encoded_type


def validate_audio_url(url: str) -> str:
    """Validate that the audio API URL is an HTTP(S) URL."""
    url = (url or "").strip() or DEFAULT_AUDIO_API
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationError(key="error.audio_url_invalid")
    return url


def validate_audio_template(api_base: str) -> str:
    """Validate an audio API prefix or ``{word}``/``{type}`` template.

    Plain prefixes (the default legacy form) are accepted as long as they are
    an http(s) URL.  Templates may reference only ``{word}`` and ``{type}``
    without conversions or format specs; stray or unclosed braces are
    rejected before the batch starts instead of failing on every note.
    """
    api = validate_audio_url(api_base)
    if "{" not in api and "}" not in api:
        return api
    formatter = string.Formatter()
    try:
        parsed = list(formatter.parse(api))
    except ValueError as exc:
        raise ValidationError(key="error.audio_template_malformed", error=exc) from exc
    for _literal, field_name, format_spec, conversion in parsed:
        if field_name is None:
            continue
        if field_name not in ("word", "type"):
            raise ValidationError(key="error.audio_template_placeholders")
        if format_spec or conversion:
            raise ValidationError(key="error.audio_template_format_spec")
    return api


def validate_sound_type(sound_type: str) -> str:
    """Validate the pronunciation type used in the URL and file name."""
    sound_type = (sound_type or "").strip()
    if sound_type == "":
        return DEFAULT_SOUND_TYPE
    if len(sound_type) > 10 or not re.fullmatch(r"[A-Za-z0-9_-]+", sound_type):
        raise ValidationError(key="error.sound_type")
    return sound_type


def validate_sleep_ms(value: object) -> int:
    """Validate and normalize the per-request sleep time in milliseconds."""
    if value is None:
        return DEFAULT_SLEEP_MS
    if isinstance(value, str):
        value = value.strip()
        if value == "":
            return DEFAULT_SLEEP_MS
    try:
        sleep_ms = int(value)
    except (TypeError, ValueError):
        raise ValidationError(key="error.sleep_number")
    if sleep_ms < 0:
        raise ValidationError(key="error.sleep_negative")
    return sleep_ms


def _is_text_like(content: bytes, content_type: str) -> bool:
    ctype = (content_type or "").lower()
    if ctype.startswith("text/") or "json" in ctype or "html" in ctype or "xml" in ctype:
        return True
    head = content[:64].lstrip().lower()
    if head.startswith((b"{", b"[", b"<!doctype", b"<html", b"<?xml")):
        return True
    return False


def parse_media_response(
    content: bytes,
    content_type: str,
    url: str,
) -> str:
    """Validate a downloaded audio response and return its file extension.

    Raises ValidationError for empty payloads, error pages or unexpected
    content types.
    """
    if not content:
        raise ValidationError(key="error.empty_response", url=url)
    ctype = (content_type or "").lower().split(";")[0].strip()
    if _is_text_like(content, ctype):
        raise ValidationError(key="error.expected_audio", type=ctype or "text", url=url)
    if content[:3] == b"ID3":
        return ".mp3"
    if len(content) >= 2 and content[0] == 0xFF and content[1] in (
        0xFB,
        0xF3,
        0xF2,
        0xF1,
        0xF9,
    ):
        return ".mp3"
    if content[:4] == b"OggS":
        return ".ogg"
    if content[:4] == b"RIFF" and content[8:12] == b"WAVE":
        return ".wav"
    if content[:4] == b"fLaC":
        return ".flac"
    if len(content) >= 12 and b"ftyp" in content[:32]:
        return ".m4a"
    if ctype.startswith("audio/") and len(content) > 100:
        if "ogg" in ctype:
            return ".ogg"
        if "wav" in ctype or "wave" in ctype:
            return ".wav"
        if "flac" in ctype:
            return ".flac"
        if "mp4" in ctype or "m4a" in ctype:
            return ".m4a"
        return ".mp3"
    raise ValidationError(key="error.not_audio", url=url)


def is_plausible_word(word: str) -> bool:
    """Return True when the field looks like a single dictionary word.

    Accepts letters from any script plus internal apostrophes and hyphens,
    which covers contractions such as ``don't`` and ``ice-cream`` while still
    rejecting empty fields, sentences with spaces and HTML markup.
    """
    word = (word or "").strip()
    if not word:
        return False
    if "<" in word or ">" in word:
        return False
    if any(ch.isspace() for ch in word):
        return False
    has_word_char = False
    for index, ch in enumerate(word):
        if ch.isalnum():
            has_word_char = True
        elif ch in ("'", "\u2019", "-"):
            if index == 0 or index == len(word) - 1:
                return False
        else:
            return False
    return has_word_char


def summarize_failures(failed_words: Sequence[str], limit: int = 18) -> str:
    """Return a compact summary of failed words for a results dialog."""
    if not failed_words:
        return ""
    shown = list(failed_words[:limit])
    extra = len(failed_words) - len(shown)
    text = ", ".join(shown)
    if extra > 0:
        text += f" ... (+{extra} more)"
    return text
