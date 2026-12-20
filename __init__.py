"""Batch Edit Tools - Anki add-on entry point."""

from __future__ import annotations

import webbrowser

from aqt.gui_hooks import browser_menus_did_init

from . import i18n
from .audio_ui import audio_start
from .tag_ui import tag_start
from .text_ui import text_start

HELP_URL = "https://ankiweb.net/shared/info/1609139780"


def open_help_page() -> None:
    webbrowser.open_new(HELP_URL)


def setup_menu(browser) -> None:
    # Pick up the profile's UI language each time the browser menu is built.
    i18n.refresh_language()
    form = getattr(browser, "form", None)
    menubar = getattr(form, "menubar", None) if form is not None else None
    if menubar is None:
        menubar = browser.menuBar()
    menu = menubar.addMenu(i18n.tr("menu.title"))

    tag = menu.addAction(i18n.tr("menu.add_tags"))
    tag.triggered.connect(lambda _: tag_start())

    text = menu.addAction(i18n.tr("menu.replace_text"))
    text.triggered.connect(lambda _: text_start())

    audio = menu.addAction(i18n.tr("menu.add_audio"))
    audio.triggered.connect(lambda _: audio_start())

    help_action = menu.addAction(i18n.tr("menu.help"))
    help_action.triggered.connect(lambda _: open_help_page())


browser_menus_did_init.append(setup_menu)
