"""Anki-Cali Draw Plus – add-on entry point.

Two drawing tools for the reviewer:
  * Blackboard  (blackboard.py)  – a frameless scratchpad window beside the card
  * Annotation  (annotation.py)  – transparent ink drawn directly on the card
  * Settings    (settings.py)    – the settings window
This file only wires them into Anki: shortcuts, menus, toolbar buttons, hooks.
"""
from __future__ import annotations

import json
from typing import Optional

from aqt import gui_hooks, mw
from aqt.operations import QueryOp
from aqt.qt import QAction, QInputDialog, QKeySequence, QShortcut, Qt, QWidget
from aqt.utils import tooltip

from .annotation import AnnotationOverlay
from .blackboard import BlackboardWindow, get_config
from .drawing_clipboard import context_drawing_name, editor_copy_action, editor_paste_mime
from .drawing_media import DRAWING_DISPLAY_STYLE, drawing_refs, read_scene
from .editor_preview import install_in_editor, on_editor_preview, register_exports
from .i18n import tr
from .media_cleanup import cleanup_after_media_sync, cleanup_menu, cleanup_previous_session
from .performance import record_performance
from .settings import SettingsDialog
from .updater import check_for_updates

NAME = "Anki-Cali Draw Plus"

_board: Optional[BlackboardWindow] = None
_editor_board: Optional[BlackboardWindow] = None
_menu_actions: dict[str, QAction] = {}
_shortcuts: dict = {}  # config key -> (QShortcut, default); kept apart from the menu items so no key text shows in names
_overlay = AnnotationOverlay()

# Toolbar icons: single-quoted attributes so they can sit inside a JSON/HTML string.
_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' width='16' height='16' fill='none' "
    "stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>{}</svg>"
)
TOOLBAR_ICONS = {
    "caliplus_board": _SVG.format(  # easel with a scribble
        "<rect x='3' y='4' width='18' height='13' rx='2'/><path d='M8 21l2-4M16 21l-2-4'/>"
        "<path d='M7 12c2-4 3 2 5-1s3 1 5-2'/>"
    ),
    "caliplus_annotate": _SVG.format(  # card with a pen
        "<rect x='3' y='3' width='14' height='18' rx='2'/><path d='M7 8h6M7 12h3'/>"
        "<path d='M13 19l6.5-6.5a1.8 1.8 0 0 1 2.5 2.5L15.5 21.5 12 22z'/>"
    ),
}


def _key(name: str, default: str) -> str:
    return get_config().get(name, default)


# --------------------------------------------------------------------------
# Actions
# --------------------------------------------------------------------------
def open_settings(parent: QWidget | None = None) -> None:
    owner = parent or mw
    active_board = parent if isinstance(parent, BlackboardWindow) and parent._ready else None
    dialog = SettingsDialog(owner, on_saved=lambda old, new: _on_settings_saved(old, new, owner),
                            performance_available=active_board is not None)
    dialog.setWindowModality(Qt.WindowModality.WindowModal)
    if owner.windowFlags() & Qt.WindowType.WindowStaysOnTopHint:
        dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
    if dialog.exec() == SettingsDialog.RECORD_PERFORMANCE:
        record_performance(active_board, mw)


def toggle_board() -> None:
    """Show/hide the blackboard window."""
    global _board
    if _board is not None and _board.isVisible() and not _board.isMinimized():
        _board.hide_panel()
        return
    if mw.state != "review":
        tooltip(tr("The blackboard is available while reviewing."))
        return
    if _board is None:
        _board = BlackboardWindow(on_toggle=toggle_board, on_settings=open_settings)
    _board.show_for_reviewer()


def open_from_editor(editor) -> None:
    note = getattr(editor, "note", None)
    if note is None:
        tooltip(tr("Select or open a note first."))
        return
    if _editor_board is not None and _editor_board.restore_minimized_editor(editor, note):
        return
    idx = editor.currentField
    if idx is None:
        idx = getattr(editor, "last_field_index", None)
    names = note.keys()
    field = names[idx] if idx is not None and 0 <= idx < len(names) else None
    _show_editor_board(editor, note, field)


def edit_from_editor(editor, filename=None) -> None:
    note = getattr(editor, "note", None)
    col = mw.col
    if note is None or col is None:
        tooltip(tr("Select or open a note first."))
        return

    def open_drawing() -> None:
        if mw.col is not col or editor.note is not note or getattr(editor, "web", None) is None:
            return
        ref = _choose_drawing(note, editor.widget, filename)
        if ref is None:
            return
        def still_open():
            return mw.col is col and editor.note is note and getattr(editor, "web", None) is not None

        def loaded(scene):
            if scene is not None and still_open() and ref in drawing_refs(ref.field, note[ref.field]):
                _show_editor_board(editor, note, ref.field, ref, scene)

        _load_drawing(col, ref.filename, editor.widget, still_open, loaded)

    editor.call_after_note_saved(open_drawing)


def _choose_drawing(note, parent, filename=None):
    refs = [ref for field in note.keys() for ref in drawing_refs(field, note[field])
            if filename is None or ref.filename == filename]
    if not refs:
        tooltip(tr("This note has no matching Cali Draw drawings."), parent=parent)
        return None
    if len(refs) == 1:
        return refs[0]
    labels = [f"{i+1}. {ref.field} ({ref.filename.split('-', 2)[-1][:12]})" for i, ref in enumerate(refs)]
    chosen, ok = QInputDialog.getItem(parent, NAME, tr("Open which drawing?"), labels, 0, False)
    return refs[labels.index(chosen)] if ok else None


def _load_drawing(col, filename, parent, still_open, loaded) -> None:
    def failed(exc):
        if still_open():
            tooltip(tr(str(exc)), parent=parent)

    QueryOp(parent=mw, op=lambda current: read_scene(current, filename) if current is col else None,
            success=loaded).failure(failed).run_in_background()


def _drawing_editor() -> BlackboardWindow:
    global _editor_board
    if _editor_board is None:
        _editor_board = BlackboardWindow(on_toggle=lambda: _editor_board.hide_panel(), on_settings=open_settings)
    return _editor_board


def _show_editor_board(editor, note, field, drawing=None, scene="") -> None:
    _drawing_editor().show_for_editor(editor, note, field, drawing, scene)


def _edit_review_drawing(web, filename) -> None:
    col, card = mw.col, mw.reviewer.card
    if col is None or mw.state != "review" or not card:
        return
    note = card.note()
    ref = _choose_drawing(note, web, filename)
    if ref is None:
        return

    def still_open():
        current = mw.reviewer.card
        return mw.col is col and mw.state == "review" and current is not None and current.id == card.id

    def loaded(scene):
        if scene is not None and still_open():
            current = col.get_note(note.id)
            if ref in drawing_refs(ref.field, current[ref.field]):
                _drawing_editor().show_review_drawing(card, current, ref, scene)

    _load_drawing(col, filename, web, still_open, loaded)


def _editor_drawing_menu(web, menu) -> None:
    editor = getattr(web, "editor", None)
    if editor is not None and (filename := context_drawing_name(web)):
        menu.addAction(tr("Edit drawing with Plus"), lambda: edit_from_editor(editor, filename))
    editor_copy_action(web, menu)


def _reviewer_drawing_menu(web, menu) -> None:
    if mw.state == "review" and web is mw.reviewer.web and (filename := context_drawing_name(web)):
        menu.addAction(tr("Edit drawing with Plus"), lambda: _edit_review_drawing(web, filename))


def toggle_zen() -> None:
    """Zen mode: hide / show every tool (blackboard and annotation mode)."""
    done = False
    if _overlay.enabled:
        _overlay.toggle_zen()
        done = True
    if _board is not None and _board.isVisible():
        _board.toggle_zen()
        done = True
    if _editor_board is not None and _editor_board.isVisible():
        _editor_board.toggle_zen()
        done = True
    if not done:
        tooltip(tr("Open the blackboard or annotation mode first."))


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
    for board in (_board, _editor_board):
        if board is not None:
            board.apply_theme()


def _on_profile_close() -> None:
    global _board, _editor_board
    _overlay.reset()
    for board in (_board, _editor_board):
        if board is not None:
            board.destroy_for_good()
    _board = _editor_board = None


def _add_editor_button(buttons: list, editor) -> None:
    """A 'draw' button in the editor toolbar of the Add, Edit Current and Browser windows."""
    if not get_config().get("show_editor_button", True):
        return
    buttons.append(
        editor.addButton(
            None,
            "caliplus_editor",
            open_from_editor,
            tip=f"{NAME}: {tr('Draw and insert into this note')}",
            label=TOOLBAR_ICONS["caliplus_board"],
            id="caliplus_editor",
            rightside=False,
        )
    )
    buttons.append(
        editor.addButton(
            None,
            "caliplus_edit",
            edit_from_editor,
            tip=f"{NAME}: {tr('Reopen a saved drawing in this note')}",
            label=TOOLBAR_ICONS["caliplus_annotate"],
            id="caliplus_edit",
            rightside=False,
        )
    )


def _add_context_menu(reviewer, menu) -> None:
    menu.addAction(f"{NAME}: {tr('Blackboard')}").triggered.connect(toggle_board)
    menu.addAction(f"{NAME}: {tr('Annotate on card')}").triggered.connect(toggle_annotation)


def _add_toolbar_links(links: list, toolbar) -> None:
    """Up to two small icon buttons in Anki's top toolbar (each can be hidden in Settings)."""
    cfg = get_config()
    if cfg.get("show_board_button", True):
        links.append(
            toolbar.create_link(
                "caliplus_board",
                tr("Blackboard"),
                toggle_board,
                tip=f"{NAME}: {tr('Blackboard')}",
                id="caliplus_board",
            )
        )
    if cfg.get("show_annotate_button", True):
        links.append(
            toolbar.create_link(
                "caliplus_annotate",
                tr("Annotate"),
                toggle_annotation,
                tip=f"{NAME}: {tr('Annotate on card')}",
                id="caliplus_annotate",
            )
        )


def _style_toolbar(web_content, context) -> None:
    """Style the Plus links and hide matching upstream actions within the toolbar views."""
    from aqt import toolbar
    from aqt.editor import Editor

    cfg = get_config()
    hide_original = cfg.get("hide_upstream_buttons", True)
    if isinstance(context, Editor):
        if hide_original and cfg.get("show_editor_button", True):
            web_content.head += "<style>#ankicali_editor{display:none!important}</style>"
        return
    # Modern Anki wraps the main toolbar in a TopToolbar context.
    if not isinstance(context, (toolbar.Toolbar, getattr(toolbar, "TopToolbar", toolbar.Toolbar))):
        return
    hidden = [f"#ankicali_{name}" for name in ("board", "annotate") if cfg.get(f"show_{name}_button", True)]
    if hide_original and hidden:
        web_content.head += "<style>" + ",".join(hidden) + "{display:none!important}</style>"
    web_content.head += (
        "<style>#caliplus_board,#caliplus_annotate{display:inline-flex!important;align-items:center;"
        "padding:2px 6px!important;margin:0 1px;border-radius:6px}"
        "#caliplus_board:hover,#caliplus_annotate:hover{background:rgba(127,127,127,.22)}</style>"
    )
    web_content.body += (
        "<script>(function(){var I=" + json.dumps(TOOLBAR_ICONS) + ";"
        "for(var id in I){var a=document.getElementById(id);if(a)a.innerHTML=I[id];}})();</script>"
    )


def _style_card_drawings(web_content, context) -> None:
    from aqt.browser.previewer import Previewer
    from aqt.reviewer import Reviewer

    if isinstance(context, (Previewer, Reviewer)):
        web_content.head += (
            '<style id="cali-plus-card-images">'
            'img[src^="cali-plus-"],img[src*="/cali-plus-"]'
            f'{{{DRAWING_DISPLAY_STYLE}}}</style>'
        )


def _on_config_updated(_cfg: dict) -> None:
    for label, action in _menu_actions.items():
        action.setText(tr(label))
    for name, (shortcut, default) in _shortcuts.items():
        shortcut.setKey(QKeySequence(_key(name, default)))
    _overlay.apply_settings()  # theme, pressure, zen mode, favourite colours
    for board in (_board, _editor_board):
        if board is not None:
            board.apply_config()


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


def _on_settings_saved(old: dict, new: dict, owner: QWidget) -> None:
    _on_config_updated({})
    _refresh_toolbar()
    if old != new:
        tooltip(tr("Settings saved."), parent=owner)


def _record_blackboard_performance() -> None:
    board = next((candidate for candidate in (_editor_board, _board)
                  if candidate and candidate.isVisible() and not candidate.isMinimized() and candidate._ready), None)
    record_performance(board, mw)


# --------------------------------------------------------------------------
# Setup
# --------------------------------------------------------------------------
def _setup() -> None:
    menu = mw.form.menuTools.addMenu(NAME)
    for label, callback in (
        ("Blackboard", toggle_board),
        ("Annotate on card", toggle_annotation),
        ("Toggle zen mode (hide all tools)", toggle_zen),
        ("Clean unused Plus drawings…", cleanup_menu),
        ("Record blackboard performance…", _record_blackboard_performance),
    ):
        _menu_actions[label] = action = menu.addAction(tr(label))
        action.triggered.connect(callback)
    menu.addSeparator()
    _menu_actions["Settings…"] = settings_action = menu.addAction(tr("Settings…"))
    settings_action.triggered.connect(lambda: open_settings())
    update_label = "Check for updates (GitHub)…"
    _menu_actions[update_label] = update_action = menu.addAction(tr(update_label))
    update_action.triggered.connect(lambda: check_for_updates(mw, update_action))

    # Keyboard shortcuts are plain QShortcuts, not menu-item shortcuts: they work the same
    # but Qt does not print the key combination next to the menu entries.
    for name, default, fn in (
        ("shortcut", "Ctrl+Alt+Shift+E", toggle_board),
        ("annotate_shortcut", "Ctrl+Alt+Shift+D", toggle_annotation),
        ("zen_shortcut", "Alt+Shift+Z", toggle_zen),
    ):
        sc = QShortcut(QKeySequence(_key(name, default)), mw)
        sc.activated.connect(fn)
        _shortcuts[name] = (sc, default)

    _overlay.open_settings = open_settings
    gui_hooks.reviewer_did_show_question.append(_on_show_question)
    gui_hooks.reviewer_did_answer_card.append(_on_answered)
    gui_hooks.reviewer_will_show_context_menu.append(_add_context_menu)
    gui_hooks.top_toolbar_did_init_links.append(_add_toolbar_links)
    gui_hooks.editor_did_init_buttons.append(_add_editor_button)
    register_exports()
    gui_hooks.editor_did_load_note.append(install_in_editor)
    if hasattr(gui_hooks, "editor_will_process_mime"):
        gui_hooks.editor_will_process_mime.append(editor_paste_mime)
    if hasattr(gui_hooks, "editor_will_show_context_menu"):
        gui_hooks.editor_will_show_context_menu.append(_editor_drawing_menu)
    if hasattr(gui_hooks, "webview_will_show_context_menu"):
        gui_hooks.webview_will_show_context_menu.append(_reviewer_drawing_menu)
    gui_hooks.webview_will_set_content.append(_style_toolbar)
    gui_hooks.webview_will_set_content.append(_style_card_drawings)
    gui_hooks.webview_did_receive_js_message.append(_overlay.on_js_message)
    gui_hooks.webview_did_receive_js_message.append(on_editor_preview)
    gui_hooks.state_did_change.append(_on_state_change)
    gui_hooks.profile_will_close.append(_on_profile_close)
    gui_hooks.profile_did_open.append(cleanup_previous_session)
    gui_hooks.media_sync_did_progress.append(cleanup_after_media_sync)
    if hasattr(gui_hooks, "theme_did_change"):  # newer Anki builds
        gui_hooks.theme_did_change.append(_on_theme_change)

    # The add-on's "Config" button opens our settings window instead of raw JSON.
    mw.addonManager.setConfigAction(__name__, open_settings)
    mw.addonManager.setConfigUpdatedAction(__name__, _on_config_updated)


_setup()
