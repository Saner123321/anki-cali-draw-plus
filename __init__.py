"""Anki-Cali Draw – add-on entry point.

Drawing tools for the reviewer and the card editor:
  * Grimoire     (grimoire.py + blackboard.py) – the drawing window beside the card, with pictures
  * Annotation  (annotation.py)  – transparent ink drawn directly on the card
  * Settings    (settings.py)    – the settings window
This file only wires them into Anki: shortcuts, menus, toolbar buttons, hooks.
"""
from __future__ import annotations

import json
import os
from typing import Optional

from aqt import gui_hooks, mw
from aqt.qt import QAction, QKeySequence, QShortcut, Qt
from aqt.utils import openLink, showInfo, tooltip

from .annotation import AnnotationOverlay
from .blackboard import BlackboardWindow, get_config, media_name, scene_from_media
from .hotkeys import HotkeysDialog
from .grimoire import GrimoireWindow, register_web_exports, store_file
from .settings import SettingsDialog

NAME = "Anki-Cali Draw"
VERSION = "1.0.0"
GITHUB_URL = "https://github.com/enceladcs/anki-cali-draw"

_board: Optional[BlackboardWindow] = None  # the Grimoire window (it replaced the blackboard)
_board_action: Optional[QAction] = None
_annot_action: Optional[QAction] = None
_zen_action: Optional[QAction] = None
_shortcuts: dict = {}  # config key -> (QShortcut, default); kept apart from the menu items so no key text shows in names
_overlay = AnnotationOverlay()

# Toolbar icons: single-quoted attributes so they can sit inside a JSON/HTML string.
_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' width='16' height='16' fill='none' "
    "stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>{}</svg>"
)
TOOLBAR_ICONS = {
    "ankicali_grimoire": _SVG.format(  # a picture with a pen
        "<rect x='3' y='4' width='15' height='13' rx='2'/><circle cx='8' cy='9' r='1.5'/>"
        "<path d='M3 15l4-4 4 4'/><path d='M14 20l6-6a1.6 1.6 0 0 1 2.2 2.2L16.2 22H14z'/>"
    ),
    "ankicali_annotate": _SVG.format(  # card with a pen
        "<rect x='3' y='3' width='14' height='18' rx='2'/><path d='M7 8h6M7 12h3'/>"
        "<path d='M13 19l6.5-6.5a1.8 1.8 0 0 1 2.5 2.5L15.5 21.5 12 22z'/>"
    ),
}
TOOLBAR_ICONS["ankicali_board"] = TOOLBAR_ICONS["ankicali_grimoire"]  # the top-toolbar button opens Grimoire


def _key(name: str, default: str) -> str:
    return get_config().get(name, default)


# --------------------------------------------------------------------------
# Actions
# --------------------------------------------------------------------------
def _dialog_parent():
    """Where our dialogs belong. While Grimoire is open (it can be a stay-on-top window when it was
    opened from the card editor) they must sit above it, or they open hidden behind Grimoire and,
    being modal, leave you unable to click anything."""
    if _board is not None and _board.isVisible():
        return _board
    return mw


def _keep_above(dialog, parent) -> None:
    if parent is not None and bool(parent.windowFlags() & Qt.WindowType.WindowStaysOnTopHint):
        dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)


def open_settings() -> None:
    parent = _dialog_parent()
    dialog = SettingsDialog(parent, on_saved=_on_settings_saved, open_hotkeys=open_hotkeys)
    _keep_above(dialog, parent)
    dialog.exec()


def open_hotkeys(parent=None) -> None:
    """Keyboard keys, tablet buttons and stylus / mouse buttons (Grimoire + annotation mode)."""
    parent = parent or _dialog_parent()
    dialog = HotkeysDialog(parent, on_saved=_on_settings_saved)
    _keep_above(dialog, parent.window() if parent is not None else None)
    dialog.exec()


def toggle_board() -> None:
    """Show/hide Grimoire. Opens anywhere; Save to card needs a card under review."""
    if _board is not None and _board.isVisible():
        _board.hide_panel()
        return
    _ensure_board().show_for_reviewer()


def open_from_editor(editor) -> None:
    """Draw while editing a note (Add / Edit Current / Browser)."""
    if getattr(editor, "note", None) is None:
        tooltip(f"{NAME}: select or open a note first.")
        return
    _ensure_board().show_for_editor(editor)


def _ensure_board() -> BlackboardWindow:
    global _board
    if _board is None:
        _board = GrimoireWindow(on_toggle=toggle_board, on_settings=open_settings)
    return _board


# --------------------------------------------------------------------------
# Reopening a picture saved into a note (right-click it in the editor or on the card)
# --------------------------------------------------------------------------
def _context_media(webview) -> Optional[str]:
    """File name of the picture that was right-clicked in a web view, or None (Qt5 and Qt6)."""
    try:
        if hasattr(webview, "lastContextMenuRequest"):  # Qt6
            request = webview.lastContextMenuRequest()
        else:  # Qt5
            request = webview.page().contextMenuData()
        if request is None:
            return None
        url = request.mediaUrl()
        if url is None or url.isEmpty():
            return None
        return media_name(url.path()) or None
    except Exception:
        return None


def _add_edit_drawing_action(menu, webview, open_it) -> None:
    name = _context_media(webview)
    if not name:
        return
    scene = scene_from_media(name)
    if scene:
        menu.addAction(f"{NAME}: Edit this drawing").triggered.connect(lambda *_: open_it(name, scene))
    elif name.startswith("cali-draw-"):
        action = menu.addAction(f"{NAME}: this drawing was saved by an older version and cannot be reopened")
        action.setEnabled(False)


def _editor_context_menu(editor_webview, menu) -> None:
    editor = getattr(editor_webview, "editor", None)
    if editor is None or getattr(editor, "note", None) is None:
        return

    def open_it(name: str, scene: str) -> None:
        board = _ensure_board()
        board.show_for_editor(editor)
        board.edit_drawing(name, scene)

    _add_edit_drawing_action(menu, editor_webview, open_it)
    _add_picture_to_grimoire_action(menu, editor_webview, editor)


def _add_picture_to_grimoire_action(menu, webview, editor) -> None:
    """Right-click any picture in the editor: put a copy of it into Grimoire (the note is not changed)."""
    name = _context_media(webview)
    if not name or mw.col is None:
        return
    path = os.path.join(mw.col.media.dir(), name)
    if not os.path.isfile(path):
        return

    def add_it() -> None:
        stored = store_file(path)
        if not stored:
            tooltip(f"{NAME}: that picture could not be opened in Grimoire.")
            return
        board = _ensure_board()
        if not board.isVisible():
            board.show_for_editor(editor)
        board.set_photo(stored)

    menu.addAction(f"{NAME}: Add picture to Grimoire").triggered.connect(lambda *_: add_it())


def _reviewer_context_menu(webview, menu) -> None:
    if mw.state != "review" or webview is not getattr(mw.reviewer, "web", None):
        return

    def open_it(name: str, scene: str) -> None:
        board = _ensure_board()
        board.show_for_reviewer()
        board.edit_drawing(name, scene)

    _add_edit_drawing_action(menu, webview, open_it)


def toggle_zen() -> None:
    """Zen mode: hide / show every tool (Grimoire and annotation mode)."""
    done = False
    if _overlay.enabled:
        _overlay.toggle_zen()
        done = True
    if _board is not None and _board.isVisible():
        _board.toggle_zen()
        done = True
    if not done:
        tooltip(f"{NAME}: open Grimoire or annotation mode first.")


def toggle_annotation() -> None:
    """Show/hide ink drawn directly on the card."""
    _overlay.toggle()


# --------------------------------------------------------------------------
# Hooks
# --------------------------------------------------------------------------
def _on_show_question(card) -> None:
    _overlay.on_new_card(card.id)
    if _board is not None:
        _board.on_new_card(card.id)


def _on_answered(reviewer, card, ease) -> None:
    _overlay.on_answered(card.id)
    if _board is not None:
        _board.on_answered(card.id)


def _on_state_change(new_state: str, old_state: str) -> None:
    cfg = get_config()
    if new_state != "review":
        _overlay.disable()
        if _board is not None and _board.is_reviewer_target() and cfg.get("auto_hide_outside_review", True):
            _board.hide_panel()
    elif cfg.get("auto_open_on_review") and (_board is None or not _board.isVisible()):
        toggle_board()


def _on_theme_change(*_args) -> None:
    _overlay.apply_theme()
    if _board is not None:
        _board.apply_theme()


def _on_profile_close() -> None:
    global _board
    _overlay.reset()
    if _board is not None:
        _board.destroy_for_good()
        _board = None


def _add_editor_button(buttons: list, editor) -> None:
    """A 'draw' button in the editor toolbar of the Add, Edit Current and Browser windows."""
    if not get_config().get("show_editor_button", True):
        return
    buttons.append(
        editor.addButton(
            None,
            "ankicali_editor",
            open_from_editor,
            tip=f"{NAME}: Grimoire - draw, add pictures and insert the result into this note",
            label=TOOLBAR_ICONS["ankicali_grimoire"],
            id="ankicali_editor",
            rightside=False,
        )
    )


def _add_context_menu(reviewer, menu) -> None:
    menu.addAction(f"{NAME}: Grimoire").triggered.connect(toggle_board)
    menu.addAction(f"{NAME}: Annotate on card").triggered.connect(toggle_annotation)


def _add_toolbar_links(links: list, toolbar) -> None:
    """Up to two small icon buttons in Anki's top toolbar (each can be hidden in Settings)."""
    cfg = get_config()
    if cfg.get("show_board_button", True):
        links.append(
            toolbar.create_link(
                "ankicali_board",
                "Grimoire",
                toggle_board,
                tip=f"{NAME}: Grimoire",
                id="ankicali_board",
            )
        )
    if cfg.get("show_annotate_button", True):
        links.append(
            toolbar.create_link(
                "ankicali_annotate",
                "Annotate",
                toggle_annotation,
                tip=f"{NAME}: draw on the card",
                id="ankicali_annotate",
            )
        )


def _style_toolbar(web_content, context) -> None:
    """Turn our text links into compact icon buttons when the toolbar page loads."""
    from aqt.toolbar import Toolbar

    cfg = get_config()
    if not isinstance(context, Toolbar):
        return
    if not (cfg.get("show_board_button", True) or cfg.get("show_annotate_button", True)):
        return
    web_content.head += (
        "<style>#ankicali_board,#ankicali_annotate{display:inline-flex!important;align-items:center;"
        "padding:2px 6px!important;margin:0 1px;border-radius:6px}"
        "#ankicali_board:hover,#ankicali_annotate:hover{background:rgba(127,127,127,.22)}</style>"
    )
    web_content.body += (
        "<script>(function(){var I=" + json.dumps(TOOLBAR_ICONS) + ";"
        "for(var id in I){var a=document.getElementById(id);if(a)a.innerHTML=I[id];}})();</script>"
    )


def _on_config_updated(_cfg: dict) -> None:
    for name, (shortcut, default) in _shortcuts.items():
        shortcut.setKey(QKeySequence(_key(name, default)))
    _overlay.apply_settings()  # theme, pressure, zen mode, favourite colours
    if _board is not None:
        _board.apply_config()


def _refresh_toolbar() -> bool:
    """Redraw Anki's top toolbar so the show/hide switches apply immediately."""
    for name in ("draw", "redraw"):
        fn = getattr(mw.toolbar, name, None)
        if callable(fn):
            try:
                fn()
                return True
            except Exception:
                continue
    return False


_SETTING_LABELS = {
    "theme": "Theme",
    "persistence": "When the card changes",
    "shortcut": "Grimoire shortcut",
    "annotate_shortcut": "Annotate shortcut",
    "zen_shortcut": "Zen shortcut",
    "zen_style": "Zen mode",
    "pressure_enabled": "Pressure sensitivity",
    "pressure_strength": "Pressure strength",
    "placement": "Grimoire position",
    "width": "Grimoire width",
    "board_opacity": "Grimoire opacity",
    "solid_background": "Solid Grimoire background",
    "auto_open_on_review": "Open Grimoire on review",
    "auto_hide_outside_review": "Hide Grimoire outside review",
    "show_board_button": "Grimoire toolbar button",
    "show_annotate_button": "Annotate toolbar button",
    "show_editor_button": "Editor draw button",
    "save_to_card": "Save to card",
    "finger_action": "Fingers on a touch screen",
    "cursor_style": "Pen cursor",
    "cursor_size": "Pen cursor size",
    "hotkeys": "Hotkeys",
    "pen_buttons": "Stylus and mouse buttons",
}


def _on_settings_saved(old: dict, new: dict) -> None:
    """Apply everything from the settings window right away, and always tell the user to
    restart Anki when something changed (a few settings only take effect after a restart)."""
    _on_config_updated({})
    _refresh_toolbar()
    changed = [
        _SETTING_LABELS.get(k, k)
        for k in sorted(set(old) | set(new))
        if k != "favorite_colors" and old.get(k) != new.get(k)
    ]
    if changed:
        showInfo(
            "Settings saved.\n\n"
            "Please restart Anki so that every change takes effect - some settings only apply "
            "after a restart.\n\nChanged: " + ", ".join(changed),
            parent=_dialog_parent(),
        )


# --------------------------------------------------------------------------
# Setup
# --------------------------------------------------------------------------
def _setup() -> None:
    global _board_action, _annot_action, _zen_action

    menu = mw.form.menuTools.addMenu(NAME)
    _board_action = QAction("Grimoire", mw)
    _board_action.triggered.connect(toggle_board)
    menu.addAction(_board_action)
    _annot_action = QAction("Annotate on card", mw)
    _annot_action.triggered.connect(toggle_annotation)
    menu.addAction(_annot_action)
    _zen_action = QAction("Toggle zen mode (hide all tools)", mw)
    _zen_action.triggered.connect(toggle_zen)
    menu.addAction(_zen_action)
    menu.addSeparator()
    hotkeys_action = QAction("Hotkeys…", mw)
    hotkeys_action.triggered.connect(lambda *_: open_hotkeys())
    menu.addAction(hotkeys_action)
    settings_action = QAction("Settings…", mw)
    settings_action.triggered.connect(open_settings)
    menu.addAction(settings_action)
    menu.addSeparator()
    about_action = QAction(f"About {NAME} {VERSION} (GitHub)…", mw)
    about_action.triggered.connect(lambda *_: openLink(GITHUB_URL))
    menu.addAction(about_action)

    # Keyboard shortcuts are plain QShortcuts, not menu-item shortcuts: they work the same
    # but Qt does not print the key combination next to the menu entries.
    for name, default, fn in (
        ("shortcut", "Ctrl+Shift+E", toggle_board),
        ("annotate_shortcut", "Ctrl+Shift+D", toggle_annotation),
        ("zen_shortcut", "Alt+Z", toggle_zen),
    ):
        sc = QShortcut(QKeySequence(_key(name, default)), mw)
        sc.activated.connect(fn)
        _shortcuts[name] = (sc, default)

    _overlay.open_settings = open_settings
    gui_hooks.reviewer_did_show_question.append(_on_show_question)
    gui_hooks.reviewer_did_answer_card.append(_on_answered)
    gui_hooks.reviewer_will_show_context_menu.append(_add_context_menu)
    gui_hooks.editor_will_show_context_menu.append(_editor_context_menu)
    gui_hooks.webview_will_show_context_menu.append(_reviewer_context_menu)
    gui_hooks.top_toolbar_did_init_links.append(_add_toolbar_links)
    gui_hooks.editor_did_init_buttons.append(_add_editor_button)
    gui_hooks.webview_will_set_content.append(_style_toolbar)
    gui_hooks.webview_did_receive_js_message.append(_overlay.on_js_message)
    gui_hooks.state_did_change.append(_on_state_change)
    gui_hooks.profile_will_close.append(_on_profile_close)
    if hasattr(gui_hooks, "theme_did_change"):  # newer Anki builds
        gui_hooks.theme_did_change.append(_on_theme_change)

    # The add-on's "Config" button opens our settings window instead of raw JSON.
    mw.addonManager.setConfigAction(__name__, open_settings)
    mw.addonManager.setConfigUpdatedAction(__name__, _on_config_updated)
    register_web_exports()  # Grimoire's pictures reach its page through Anki's own web server


_setup()
