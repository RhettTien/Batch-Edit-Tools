# Batch Edit Tools

[简体中文](README.zh_CN.md) | **English**

Batch add tags from a word list, batch replace or clear field content, and batch
add audio pronunciations to Anki notes.

> **Back up your collection first.** These tools change many notes at once.
> A batch change is saved as a single Anki undo step, so it can be reverted
> from Anki's undo menu. The interface follows Anki's UI language (English or
> Simplified Chinese).

## Screenshots (earlier UI)

> These screenshots are from an earlier version. The layout and several labels
> have changed; the **All** and **SaveFolder** buttons shown below were
> removed, and clearing a field is now a checkbox. Use them only as a rough
> reference.

![Batch Edit Tools dialogs](screenshot/white.png)

![Batch Edit Tools dialogs in dark mode](screenshot/black.png)

![Browser menu entry](screenshot/start.png)

![Batch Add Tag dialog](screenshot/tag_01.png)

![Batch Replace Text dialog](screenshot/text_01.png)

![Batch Add Audio dialog](screenshot/audio_01.png)

## Features

### Batch Add Tag

- Filter notes with an optional tag and compare one field against a word list.
- Matching is an **exact word match** (after trimming whitespace) in both
  modes, so searching `car` never tags a note whose field is `card`.
- The tag to add is required; notes that already have it are skipped.
- Word lists: `.txt` (UTF-8, UTF-16 or GB18030; blank lines ignored),
  `.xls`, `.xlsx` (first sheet, first column).
- Notes are processed once even if they have multiple cards.
- Reopen the browser window to see new tags.

### Batch Replace Text

- A tag and field name are required; notes with the tag are processed once.
- **Replace As HTML**: replacement text is inserted verbatim. Without it, plain
  text is HTML-escaped and line breaks become `<br>`.
- **Clear the whole field** empties matching field content. Both modes ask for
  confirmation and are saved as one undo step.
- A missing field or a note that fails to update is skipped and reported in the
  result summary.

### Batch Add Audio

- Reads the word from a source field of notes with the selected tag, downloads
  its pronunciation, stores it through Anki's media manager in
  `collection.media`, and appends `[sound:filename]` to the target field.
- Default API: `https://dict.youdao.com/dictvoice?audio=` with a sound type of
  `0` (US) or `1` (UK). A custom API can be an http(s) prefix, or a template
  containing `{word}` and/or `{type}`, e.g.
  `https://example.com/audio/{word}?type={type}`. Only those placeholders are
  supported.
- Downloads check HTTP status and content type/audio header. Existing media
  files are reused instead of downloaded again. Per-note failures are skipped
  and reported; they do not stop the batch.
- Generated filenames are sanitized; path separators and `..` are not allowed.
- Files are always stored in Anki's media folder, so no folder picker is shown.

## Background tasks, progress and undo

- All three tools run on a background thread so Anki stays responsive. A
  progress dialog shows progress; close/Esc on it requests cancellation.
- Cancelling stops the batch and keeps changes already made as one undo step.
- While a task is running, closing its dialog is blocked; wait for completion
  or cancel from the progress dialog. Reopening a tool reuses the existing
  dialog.

## Installation

Requires Anki 2.1.61 or newer (desktop only, tested on Windows). Python 3.9+.

1. Download the `.ankiaddon` release, or build one:
   `python scripts/build_addon.py`
2. In Anki: Tools → Add-ons → Install from file, then choose the `.ankiaddon`.
3. The tools appear under **Tools → Batch Edit Tools** when you open Browse.

Dependencies: Anki provides `aqt`, Qt (PyQt5/PyQt6) and its Python environment.
Install `requests` if it is not already present (see `requirements.txt`).
`xlrd_local/` is bundled for spreadsheet parsing.

## Development

```powershell
python -m unittest discover -s tests -v
python scripts/build_addon.py
```

Repository layout:

- `__init__.py` – add-on entry point and browser menu
- `logic.py` – pure helpers (word lists, search escaping, replacement, filenames, audio URLs)
- `i18n.py` – English / Simplified Chinese strings
- `tag_function.py`, `text_function.py`, `audio_function.py` – batch operations
- `task_runner.py`, `anki_compat.py` – background task runner and undo/media helpers
- `dialogs.py`, `tag_ui.py`, `text_ui.py`, `audio_ui.py` – Qt dialogs
- `xlrd_local/` – bundled xlrd subset for `.xls`/`.xlsx`
- `tests/` – unit tests
- `scripts/build_addon.py` – package builder

Note: changes are unit-tested with fake collections; verify in real Anki
before release.

## Licence

Apache License 2.0. See [LICENSE](LICENSE).

`xlrd_local/` is a modified subset of xlrd 1.2.0 (Copyright Stephen John
Machin, Lingfo Pty Ltd, and contributors; portions Copyright David Giffin)
distributed under a BSD-style licence. See [xlrd_local/LICENSE](xlrd_local/LICENSE)
for the full terms; the Apache License 2.0 does not override them.
