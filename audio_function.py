"""Fetch pronunciations and attach them to notes.

Network and file I/O happen without touching Qt, so the batch task can run in
a background thread.  Media files are stored through Anki's media manager.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Tuple

import requests

from .anki_compat import UndoSession
from .i18n import tr
from .logic import (
    AUDIO_EXTENSIONS,
    BatchCancelled,
    BatchResult,
    DEFAULT_AUDIO_API,
    DEFAULT_PREFIX,
    DEFAULT_SLEEP_MS,
    ValidationError,
    build_audio_stem,
    build_audio_url,
    is_plausible_word,
    parse_media_response,
    tag_search,
    validate_audio_template,
    validate_audio_url,
    validate_sleep_ms,
    validate_sound_type,
)

# ``progress(done, total, current_item)`` returns False to stop early.
ProgressCallback = Callable[..., bool]

REQUEST_TIMEOUT = (10, 30)
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/86.0.4240.198 Safari/537.36"
)


@dataclass
class AudioOptions:
    find_field: str
    save_field: str
    prefix: str = DEFAULT_PREFIX
    sound_type: str = "0"
    api: str = DEFAULT_AUDIO_API
    sleep_ms: int = DEFAULT_SLEEP_MS

    @classmethod
    def validated(
        cls,
        *,
        find_field: str,
        save_field: str,
        prefix: str,
        sound_type: str,
        api: str,
        sleep_time: object,
    ) -> "AudioOptions":
        find_field = (find_field or "").strip()
        save_field = (save_field or "").strip()
        if not find_field:
            raise ValidationError(key="error.read_field_empty")
        if not save_field:
            raise ValidationError(key="error.write_field_empty")
        prefix = (prefix or "").strip() or DEFAULT_PREFIX
        return cls(
            find_field=find_field,
            save_field=save_field,
            prefix=prefix,
            sound_type=validate_sound_type(sound_type),
            api=validate_audio_template(api),
            sleep_ms=validate_sleep_ms(sleep_time),
        )


def _download_audio(
    session: requests.Session,
    url: str,
    *,
    timeout: Tuple[float, float] = REQUEST_TIMEOUT,
    retries: int = 2,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> Tuple[bytes, str]:
    """Return ``(content, extension)``; retry transient network errors."""
    for attempt in range(retries + 1):
        if cancel_check is not None and cancel_check():
            raise BatchCancelled(tr("error.cancelled"))
        try:
            response = session.get(
                url, timeout=timeout, headers={"User-Agent": USER_AGENT}
            )
            if cancel_check is not None and cancel_check():
                raise BatchCancelled(tr("error.cancelled"))
            if response.status_code != 200:
                raise ValidationError(
                    key="error.http_status", status=response.status_code, url=url
                )
            content_type = response.headers.get("Content-Type", "")
            ext = parse_media_response(response.content, content_type, url)
            return response.content, ext
        except BatchCancelled:
            raise
        except requests.RequestException as exc:
            if attempt < retries:
                _sleep_interruptible(0.5 * (attempt + 1), cancel_check)
                continue
            raise ValidationError(key="error.download_failed", url=url, error=exc) from exc
    raise ValidationError(key="error.download_failed_short", url=url)


def _sleep_interruptible(seconds: float, cancel_check: Optional[Callable[[], bool]]) -> None:
    """Sleep up to ``seconds``, waking early if cancellation is requested."""
    if cancel_check is None:
        time.sleep(seconds)
        return
    deadline = time.monotonic() + seconds
    while True:
        if cancel_check():
            raise BatchCancelled(tr("error.cancelled"))
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(remaining, 0.05))


def _existing_media(media: Any, stem: str) -> str:
    """Return an existing media file name for ``stem`` if one is present."""
    for ext in AUDIO_EXTENSIONS:
        candidate = stem + ext
        try:
            if media.have(candidate):
                return candidate
        except Exception:
            continue
    return ""


def _attach_sound(note: Any, save_field: str, filename: str) -> bool:
    """Append a ``[sound:...]`` reference, preserving other field content."""
    current = note[save_field]
    sound = f"[sound:{filename}]"
    if sound in current:
        return False
    value = current.strip()
    value = (value + " " + sound).strip() if value else sound
    note[save_field] = value
    return True


def run_add_audio(
    select_tag_value: str,
    find_field_name: str,
    save_field_name: str,
    prefix_name: str,
    emit_sound_type: str,
    audio_api: str,
    sleep_time: object,
    *,
    col: Any,
    progress: Optional[ProgressCallback] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
    session: Optional[requests.Session] = None,
) -> BatchResult:
    """Download and attach pronunciations for notes matching a tag.

    - Per-note failures (empty field, non-word content, missing field, network
      or format errors) are collected and skipped; the batch continues.
    - Files are written through ``col.media.write_data`` so Anki's media
      database stays consistent; an existing media file is reused instead of
      downloading again.
    - Existing ``[sound:...]`` references in the target field are preserved;
      duplicates are not added.
    - The whole change set is saved as a single undo entry.
    """
    tag = (select_tag_value or "").strip()
    if not tag:
        raise ValidationError(key="error.tag_empty")
    options = AudioOptions.validated(
        find_field=find_field_name,
        save_field=save_field_name,
        prefix=prefix_name,
        sound_type=emit_sound_type,
        api=audio_api,
        sleep_time=sleep_time,
    )

    note_ids = list(col.find_notes(tag_search(tag)))
    result = BatchResult(total=len(note_ids))
    if not note_ids:
        return result

    own_session = session is None
    session = session or requests.Session()
    undo = UndoSession(col, tr("undo.add_audio"))
    try:
        for index, note_id in enumerate(note_ids):
            if cancel_check is not None and cancel_check():
                result.cancelled = True
                break
            if progress is not None and not progress(index, len(note_ids), ""):
                result.cancelled = True
                break
            if index and options.sleep_ms:
                try:
                    _sleep_interruptible(options.sleep_ms / 1000, cancel_check)
                except BatchCancelled:
                    result.cancelled = True
                    break

            label = tr("failure.label_note", nid=note_id)
            try:
                note = col.get_note(note_id)
                if options.find_field not in note:
                    raise ValidationError(key="error.missing_field", field=options.find_field)
                if options.save_field not in note:
                    raise ValidationError(key="error.missing_field", field=options.save_field)
                raw_word = (note[options.find_field] or "").strip()
                if not raw_word:
                    raise ValidationError(key="error.empty_word_field")
                if not is_plausible_word(raw_word):
                    raise ValidationError(key="error.not_single_word", word=repr(raw_word))
                label = raw_word
                stem = build_audio_stem(raw_word, options.prefix, options.sound_type)
                filename = _existing_media(col.media, stem)
                if not filename:
                    url = build_audio_url(options.api, raw_word, options.sound_type)
                    content, ext = _download_audio(
                        session, url, cancel_check=cancel_check
                    )
                    filename = stem + ext
                    stored = col.media.write_data(filename, content)
                    if stored and stored != filename:
                        filename = stored
                if not _attach_sound(note, options.save_field, filename):
                    result.skipped += 1
                    continue
                undo.save(note)
                result.updated += 1
            except BatchCancelled:
                result.cancelled = True
                break
            except Exception as exc:
                result.skipped += 1
                result.failed.append(f"{label}: {exc}")
    finally:
        try:
            result.changes = undo.finish()
        finally:
            if own_session:
                session.close()
    return result


def add_audio(
    select_tag_value: str,
    find_word_name_value: str,
    save_field_name_value: str,
    prefix_name: str,
    emit_sound_type: str,
    audio_API: str,
    sleep_time: object,
    folder_path: str = "",
) -> BatchResult:
    """Compatibility wrapper using ``aqt.mw.col`` (blocking, main thread).

    ``folder_path`` is accepted for backward compatibility and ignored; files
    are always stored in Anki's media folder through the media manager.
    """
    from aqt import mw

    return run_add_audio(
        select_tag_value,
        find_word_name_value,
        save_field_name_value,
        prefix_name,
        emit_sound_type,
        audio_API,
        sleep_time,
        col=mw.col,
    )
