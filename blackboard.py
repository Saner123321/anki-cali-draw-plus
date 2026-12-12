"""Anki-Cali Draw Plus blackboard window.

A small top-level tool window that hosts the bundled drawing page (web/board.html) inside
an ``AnkiWebView`` (QtWebEngine). Using AnkiWebView gives us, for free:

* ``pycmd(...)`` in JavaScript  -> ``_on_bridge_cmd`` in Python
* ``web.eval`` / ``web.evalWithCallback`` for Python -> JavaScript calls

Why a separate window and not a dock/child widget?
Anki's reviewer shortcuts (Space, 1-4, ...) are window-level QShortcuts on the
main window. Anything embedded in that window would trigger them while you
type or pick tools while drawing. A top-level tool window is a separate
shortcut context, so drawing never answers your cards by accident.
"""
from __future__ import annotations

import base64
import json
import math
import os
import re
import sys
from dataclasses import dataclass
from typing import Any, Callable, Optional

from aqt import mw, qt
from aqt.operations import CollectionOp
from aqt.qt import (
    QHBoxLayout,
    QColor,
    QEvent,
    QGridLayout,
    QInputDialog,
    QLabel,
    QToolButton,
    QGuiApplication,
    QKeySequence,
    QPoint,
    QRect,
    QRubberBand,
    QShortcut,
    QSize,
    QTimer,
    Qt,
    QWebEngineSettings,
    QWidget,
)
from aqt.theme import theme_manager
from aqt.utils import askUser, restoreGeom, saveGeom, tooltip
from aqt.webview import AnkiWebView

from .drawing_clipboard import copy_drawing, paste_strokes
from .drawing_media import (DEFAULT_IMAGE_HTML, MAX_PNG_BYTES, MAX_SVG_BYTES, DrawingRef, compact_svg,
                            drawing_refs, embed_png_scene, media_name)
from .i18n import tr, web_strings
from .media_cleanup import queue_media_check

if sys.platform == "win32":
    from . import windows_snap

    _mouse_message_info = windows_snap.mouse_message_info
else:
    windows_snap = None
    _mouse_message_info = None

ADDON = mw.addonManager.addonFromModule(__name__)
GEOM_KEY = "caliDrawPlusBoard"
DEFAULT_PLACEMENT = "right_half"
EDGE = 5  # px of frame around the web view that acts as the resize border

PALETTE = {
    "light": {"bar": "#f4f4f8", "fg": "#1e1e1e", "bd": "#e1e1ea"},
    "dark": {"bar": "#232329", "fg": "#e6e6e6", "bd": "#3a3a45"},
}
MAX_STASHED_SCENES = 300

DEFAULT_SAVE = {
    "paste_mode": "ask",  # "ask" every time, or "field" = always target_field
    "target_field": "",  # "" = last field of the note
    "insert_position": "end",  # "end" | "start" | "replace"
    "image_html": DEFAULT_IMAGE_HTML,
    "export_scale": 2,
    "export_format": "svg",
    "export_dark_mode": False,
    "export_background": True,
}


def get_config() -> dict:
    return mw.addonManager.getConfig(ADDON) or {}


_LEGACY_IMAGE_HTML = {'<img src="{filename}">', '<img src="{filename}" width="{width}">'}


def save_config() -> dict:
    """The ``save_to_card`` section merged over defaults (user may omit keys)."""
    cfg = {**DEFAULT_SAVE, **(get_config().get("save_to_card") or {})}
    if cfg["image_html"].strip() in _LEGACY_IMAGE_HTML:  # old defaults saved by earlier versions
        cfg["image_html"] = DEFAULT_SAVE["image_html"]
    return cfg


def export_settings() -> dict:
    config = save_config()
    try:
        scale = max(0.25, min(8.0, float(config["export_scale"])))
    except (TypeError, ValueError):
        scale = 1.0
    return {
        "scale": scale,
        "exportFormat": config["export_format"],
        "exportDark": bool(config["export_dark_mode"]),
        "exportBackground": bool(config["export_background"]),
    }


def _img_html(template: str, filename: str, width: Optional[int]) -> str:
    html = template.format(filename=filename, width=width or "")
    return html.replace(' width=""', "")  # no usable width: let the card decide


DEFAULT_FAVORITES = ["#e03131", "#1971c2", "#2f9e44", "#f08c00", "#9c36b5"]
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
DRAWING_SETTINGS_LISTENERS: list = []  # blackboards and annotation overlay


def get_favorites() -> list:
    """Always exactly five valid #rrggbb colours."""
    out = list(DEFAULT_FAVORITES)
    raw = get_config().get("favorite_colors") or []
    for i, c in enumerate(raw[:5]):
        if isinstance(c, str) and _HEX.match(c):
            out[i] = c.lower()
    return out


def save_favorites(colors) -> list:
    out = list(DEFAULT_FAVORITES)
    for i, c in enumerate(list(colors)[:5]):
        if isinstance(c, str) and _HEX.match(c):
            out[i] = c.lower()
    _save_drawing_setting("favorite_colors", out)
    return out


def _save_drawing_setting(key, value) -> None:
    cfg = dict(get_config())
    if cfg.get(key) == value:
        return
    cfg[key] = value
    mw.addonManager.writeConfig(ADDON, cfg)
    for listener in list(DRAWING_SETTINGS_LISTENERS):
        try:
            listener()
        except Exception:  # a closed window must not break the others
            pass


def _pen_width(value) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        width = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if 1 <= width <= 40 and width == round(width * 2) / 2:
        return width
    return None


def save_pen_width(value) -> None:
    width = _pen_width(value)
    if width is not None:
        _save_drawing_setting("pen_width", width)


def pressure_value() -> float:
    """0.0 = pressure sensitivity off, otherwise strength 0..1."""
    cfg = get_config()
    if not cfg.get("pressure_enabled", True):
        return 0.0
    try:
        return max(0.0, min(1.0, float(cfg.get("pressure_strength", 70)) / 100))
    except (TypeError, ValueError):
        return 0.7


def input_settings() -> dict:
    cfg = get_config()
    return {
        "penWidth": _pen_width(cfg.get("pen_width")) or 3,
        "touchMode": cfg.get("touch_mode", "pan"),
        "cursorShape": cfg.get("cursor_shape", "cross"),
        "cursorSize": cfg.get("cursor_size", 24),
    }


def zen_mode() -> str:
    # key is "zen_style" (not the old "zen_mode") so that everyone gets the new default: hide while writing
    mode = get_config().get("zen_style", "writing")
    return mode if mode in ("off", "toggle", "writing") else "writing"


def _event_pos(ev):
    """QMouseEvent position as a QPoint on both Qt5 and Qt6."""
    return ev.position().toPoint() if hasattr(ev, "position") else ev.pos()


def _global_pos(ev) -> QPoint:
    return ev.globalPosition().toPoint() if hasattr(ev, "globalPosition") else ev.globalPos()


@dataclass
class EditorTarget:
    editor: Any
    note: Any
    field: str | None
    drawing: DrawingRef | None

    def current_note(self):
        note = getattr(self.editor, "note", None)
        if getattr(self.editor, "web", None) is not None and note is not None:
            if note is self.note or (note.id and note.id == self.note.id):
                return note
        return None


@dataclass
class ReviewDrawingTarget:
    col: Any
    card_id: int
    note: Any
    field: str
    drawing: DrawingRef
    editor = None

    def current_note(self):
        card = mw.reviewer.card if mw.state == "review" and mw.col is self.col else None
        if card and card.id == self.card_id and card.nid == self.note.id:
            return card.note()
        return None


class BlackboardWebView(AnkiWebView):
    def eventFilter(self, obj, event):  # noqa: N802
        # Adapt upstream's Qt touchpad path. Wheel and touchscreen events still use DOM input.
        if (event is not None and event.type() == QEvent.Type.NativeGesture
                and event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture):
            pos = event.position()
            factor = 1 + event.value()
            if math.isfinite(factor) and getattr(self.parent(), "_ready", False):
                self.eval(f"ankiBridge.zoomBy({max(.2, factor):.8f},{pos.x():.3f},{pos.y():.3f})")
            return True
        return super().eventFilter(obj, event)


class DragBar(QWidget):
    """Native window actions for the frameless blackboard."""

    def __init__(self, board, on_settings) -> None:
        super().__init__()
        self.board = board
        self._press: tuple[QPoint, QPoint] | None = None
        self._drag_offset: QPoint | None = None
        self._drag_point: QPoint | None = None
        self._move_timer = QTimer(self)
        self._move_timer.setSingleShot(True)
        self._move_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._move_timer.setInterval(16)
        self._move_timer.timeout.connect(self._update_drag)
        self._snap_target: windows_snap.SnapTarget | None = None
        self._snapped: windows_snap.Bounds | None = None
        self._unsnapped_size = QSize()
        self._preview: QRubberBand | None = None
        self.setObjectName("ankidrawBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(34)
        self.layout_row = QHBoxLayout(self)
        self.layout_row.setContentsMargins(10, 0, 4, 0)
        self.layout_row.setSpacing(2)
        self.layout_row.addWidget(QLabel("Anki-Cali Draw Plus"))
        self.layout_row.addStretch(1)
        self.settings_button = self._button("\u2699", lambda: on_settings(board)) if on_settings else None
        self.minimize_button = self._button("\u2212", board.minimize_panel)
        self.maximize_button = self._button("\u25a1", board.toggle_maximized)
        self.close_button = self._button("\u2715", board.hide_panel)
        self.refresh_labels()

    def _button(self, glyph, clicked) -> QToolButton:
        button = QToolButton()
        button.setText(glyph)
        button.setFixedSize(34, self.height())
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(clicked)
        self.layout_row.addWidget(button)
        return button

    def refresh_labels(self) -> None:
        maximized = self.board.isMaximized()
        self.maximize_button.setText("\u2750" if maximized else "\u25a1")
        for button, label in (
            (self.settings_button, "Settings"),
            (self.minimize_button, "Minimize"),
            (self.maximize_button, "Restore" if maximized else "Maximize"),
            (self.close_button, "Hide (your drawing is kept)"),
        ):
            if button is not None:
                button.setToolTip(tr(label))
                button.setAccessibleName(tr(label))

    def restyle(self, c: dict) -> None:
        self.setStyleSheet(
            f"#ankidrawBar{{background:{c['bar']};}}"
            f"QLabel{{color:{c['fg']};font-weight:600;font-size:12px;}}"
            f"QToolButton{{color:{c['fg']};border:none;font-size:16px;border-radius:6px;}}"
            "QToolButton:hover{background:rgba(127,127,127,.25);}"
        )

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        if windows_snap:
            self._press = _global_pos(ev), self.mapTo(self.board, _event_pos(ev))
            self.grabMouse()
            ev.accept()
        elif not self.board.isMaximized():
            handle = self.window().windowHandle()
            if handle:
                handle.startSystemMove()

    def is_snapped(self) -> bool:
        return self._snapped is not None

    def clear_snap(self) -> None:
        if self._snapped is not None:
            self._snapped = None
            self.board.set_snapped_frame(False)

    def restore_snap(self) -> None:
        if self._snapped is None or self.board.isMinimized() or self.board.isMaximized():
            return
        hwnd = int(self.board.winId())
        self.board.set_snapped_frame(True)
        if windows_snap.window_bounds(hwnd) != self._snapped and not windows_snap.set_bounds(hwnd, self._snapped):
            self.clear_snap()

    def snap_to(self, bounds, normal_size=None) -> None:
        self._unsnapped_size = normal_size or self.board.size()
        self._snapped = bounds
        self.restore_snap()

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        if self._press is None:
            return
        if not ev.buttons() & Qt.MouseButton.LeftButton:
            self._end_drag()
            return
        point = _global_pos(ev)
        if self._drag_offset is None:
            origin, offset = self._press
            if (point - origin).manhattanLength() < QGuiApplication.styleHints().startDragDistance():
                return
            fraction = offset.x() / max(1, self.board.width())
            if self.board.isMaximized():
                self.board.showNormal()
                offset.setX(round(fraction * self.board.width()))
            was_snapped = self.is_snapped()
            self.clear_snap()
            if was_snapped:
                self.board.resize(self._unsnapped_size)
                offset.setX(round(fraction * self.board.width()))
            self._drag_offset = offset

        # Move the WebEngine window at most once per frame during drag. Keep
        # only the latest position if pointer events arrive faster than that.
        self._drag_point = point
        if not self._move_timer.isActive():
            self._update_drag()

    def _move_window(self, point: QPoint) -> None:
        screen = QGuiApplication.screenAt(point)
        top_left = point - self._drag_offset
        if screen is not None:
            top_left.setY(max(top_left.y(), screen.availableGeometry().top()))
        if top_left != self.board.pos():
            self.board.move(top_left)

    def _update_drag(self) -> None:
        if self._drag_point is None:
            return
        point, self._drag_point = self._drag_point, None
        self._move_timer.start()
        self._move_window(point)
        target = windows_snap.current_target(self._snap_target)
        if target == self._snap_target:
            return
        self._snap_target = target
        if target is None:
            if self._preview is not None:
                self._preview.hide()
        else:
            self._show_preview(target.bounds)

    def _show_preview(self, bounds: windows_snap.Bounds) -> None:
        if self._preview is None:
            self._preview = QRubberBand(QRubberBand.Shape.Rectangle)
            self._preview.setWindowFlags(Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
                                         | Qt.WindowType.WindowTransparentForInput
                                         | Qt.WindowType.WindowDoesNotAcceptFocus)
            self._preview.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
            self.destroyed.connect(self._preview.deleteLater)
        if not self._preview.isVisible():
            self._preview.show()
        hwnd = int(self._preview.winId())
        if windows_snap.window_bounds(hwnd) != bounds:
            windows_snap.set_bounds(hwnd, bounds)

    def _end_drag(self) -> None:
        self._move_timer.stop()
        self._press = self._drag_offset = None
        self._drag_point = None
        self._snap_target = None
        if QWidget.mouseGrabber() is self:
            self.releaseMouse()
        if self._preview is not None:
            self._preview.hide()

    def mouseReleaseEvent(self, ev) -> None:  # noqa: N802
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        target = None
        if self._drag_offset is not None:
            target = windows_snap.current_target(self._snap_target)
            if target is None:
                self._move_window(_global_pos(ev))
        self._end_drag()
        if target is not None:
            self.snap_to(target.bounds)

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.MouseButton.LeftButton:
            self._end_drag()
            self.board.toggle_maximized()

    def hideEvent(self, ev) -> None:  # noqa: N802
        self._end_drag()
        super().hideEvent(ev)

    def event(self, ev) -> bool:
        if ev.type() == QEvent.Type.UngrabMouse and self._press is not None:
            self._end_drag()
        return super().event(ev)


class ResizeStrip(QWidget):
    """Keep the resize cursor on the outer frame and out of the drawing view."""

    def __init__(self, board, *, horizontal: bool) -> None:
        super().__init__(board)
        self.board = board
        self.setMouseTracking(True)
        self.setTabletTracking(True)
        if horizontal:
            self.setFixedHeight(EDGE)
        else:
            self.setFixedWidth(EDGE)

    def _edges(self, ev) -> Qt.Edge | None:
        if hasattr(ev, "pointingDevice"):
            if ev.pointingDevice().pointerType() != qt.QPointingDevice.PointerType.Generic:
                return None
        elif ev.source() != Qt.MouseEventSource.MouseEventNotSynthesized:
            return None
        # Windows also promotes some pen and touch input to legacy mouse messages.
        if _mouse_message_info and (_mouse_message_info() & 0xFFFFFF00) == 0xFF515700:
            return None
        return self.board._edges_at(self.mapTo(self.board, _event_pos(ev)))

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        edges = self._edges(ev)
        if not edges:
            self.unsetCursor()
            return
        horizontal = edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge)
        vertical = edges & (Qt.Edge.TopEdge | Qt.Edge.BottomEdge)
        if horizontal and vertical:
            forward = edges in (Qt.Edge.LeftEdge | Qt.Edge.TopEdge, Qt.Edge.RightEdge | Qt.Edge.BottomEdge)
            self.setCursor(Qt.CursorShape.SizeFDiagCursor if forward else Qt.CursorShape.SizeBDiagCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeHorCursor if horizontal else Qt.CursorShape.SizeVerCursor)

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        edges = self._edges(ev)
        if edges and ev.button() == Qt.MouseButton.LeftButton:
            self.board.windowHandle().startSystemResize(edges)

    def tabletEvent(self, ev) -> None:  # noqa: N802
        self.unsetCursor()
        ev.accept()

    def leaveEvent(self, ev) -> None:  # noqa: N802
        self.unsetCursor()
        super().leaveEvent(ev)


class BlackboardWindow(QWidget):
    def __init__(
        self,
        on_toggle: Callable[[], None],
        on_settings: Optional[Callable[[QWidget], None]] = None,
    ) -> None:
        flags = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                 | Qt.WindowType.WindowMinimizeButtonHint | Qt.WindowType.WindowMaximizeButtonHint)
        super().__init__(mw, flags)
        self._on_toggle = on_toggle
        self._ready = False  # becomes True when the JS side says "calidraw:ready"
        self._queue: list[tuple[str, Optional[Callable]]] = []
        self._scenes: dict[int, str] = {}  # card id -> serialized elements (per_card mode)
        self._current_cid: Optional[int] = None
        self._placed = False
        self._placement_settings = None
        self._placement_anchor: QRect | None = None
        self._destroying = False
        self._target: EditorTarget | ReviewDrawingTarget | None = None
        self._session = 0
        self._saving = None
        self._switching = False
        self._translucent = False  # real see-through window (only when opacity < 100%)
        self._zen_hidden = False  # title bar hidden because the page is in zen mode

        self.setObjectName(GEOM_KEY)
        self.setWindowTitle("Anki-Cali Draw Plus")
        self.resize(int(get_config().get("width", 620)), 640)

        self.web = BlackboardWebView(parent=self, title="calidraw")
        # The canvas consumes Ctrl+wheel in JavaScript. Anki's disable_zoom()
        # would swallow the native event before it reaches the canvas.
        self.web.set_bridge_command(self._on_bridge_cmd, self)

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.bar = DragBar(self, on_settings)
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        top, bottom = (ResizeStrip(self, horizontal=True) for _ in range(2))
        left, right = (ResizeStrip(self, horizontal=False) for _ in range(2))
        self._resize_strips = (top, bottom, left, right)
        layout.addWidget(top, 0, 0, 1, 3)
        layout.addWidget(left, 1, 0, 2, 1)
        layout.addWidget(self.bar, 1, 1)
        layout.addWidget(self.web, 2, 1)
        layout.addWidget(right, 1, 2, 2, 1)
        layout.addWidget(bottom, 3, 0, 1, 3)
        layout.setRowStretch(2, 1)
        layout.setColumnStretch(1, 1)

        # Window-local copy of the toggle shortcut (main-window shortcuts do not
        # fire while this separate window has focus).
        self._shortcut = QShortcut(QKeySequence(), self)
        self._shortcut.activated.connect(self._on_toggle)
        self._zen_shortcut = QShortcut(QKeySequence(), self)
        self._zen_shortcut.activated.connect(self.toggle_zen)
        DRAWING_SETTINGS_LISTENERS.append(self._push_settings)

        self.apply_config()
        self.web.setHtml(self._page_html())

    # ------------------------------------------------------------------
    # Setup helpers
    # ------------------------------------------------------------------
    def _resolve_theme(self) -> str:
        theme = get_config().get("theme", "auto")
        if theme in ("light", "dark"):
            return theme
        return "dark" if theme_manager.night_mode else "light"

    def _js_settings(self) -> dict:
        return {
            "opacity": self._opacity(),
            "hardwareAcceleration": bool(get_config().get("hardware_acceleration", True)),
            "paper": get_config().get("board_paper", "plain"),
            "pressure": pressure_value(),
            "strings": web_strings(),
            **input_settings(),
            "zen": zen_mode(),
            "zenKey": get_config().get("zen_shortcut", "Alt+Shift+Z"),
            "favs": get_favorites(),
            **export_settings(),
        }

    def _push_settings(self) -> None:
        """Settings changed: the page is loaded once, so tell it the new values."""
        self._run(f"ankiBridge.configure({json.dumps(self._js_settings())})")

    def _page_html(self) -> str:
        """Inline the settings and load the page with setHtml (no web server,
        no URL paths: nothing that can go 'Invalid path')."""
        settings = {"theme": self._resolve_theme(), **self._js_settings()}
        web = os.path.join(os.path.dirname(__file__), "web")
        with open(os.path.join(web, "board.html"), encoding="utf-8") as f:
            html = f.read()
        with open(os.path.join(web, "core.js"), encoding="utf-8") as f:
            core = f.read()
        with open(os.path.join(web, "gpu-tiles.js"), encoding="utf-8") as f:
            gpu_tiles = f.read()
        with open(os.path.join(web, "scene.js"), encoding="utf-8") as f:
            scene = f.read()
        with open(os.path.join(web, "performance.js"), encoding="utf-8") as f:
            performance = f.read()
        html = html.replace("/*SETTINGS*/", f"window.ANKI_SETTINGS = {json.dumps(settings)};")
        return (html.replace("/*CORE*/", core).replace("/*GPU_TILES*/", gpu_tiles)
                .replace("/*SCENE*/", scene).replace("/*PERFORMANCE*/", performance))

    def apply_config(self) -> None:
        cfg = get_config()
        self.web.settings().setAttribute(
            QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled,
            bool(cfg.get("hardware_acceleration", True)),
        )
        self._shortcut.setKey(QKeySequence(cfg.get("shortcut", "Ctrl+Alt+Shift+E")))
        self._zen_shortcut.setKey(QKeySequence(cfg.get("zen_shortcut", "Alt+Shift+Z")))
        self.setWindowOpacity(1.0)  # QtWebEngine ignores window opacity; fade the page instead
        was_visible = self.isVisible()
        state = self.windowState()
        if self._sync_translucency() and was_visible:
            self._attach_to_owner()
            self.setWindowState(state)
            self.show()  # the native window was recreated
            self.bar.restore_snap()
        self._push_settings()
        self.bar.refresh_labels()
        settings = (cfg.get("placement", DEFAULT_PLACEMENT), cfg.get("width", 620))
        if settings != self._placement_settings:
            self._placement_settings = settings
            self._placed = False
            if self.isVisible() and not (self.isMinimized() or self.isMaximized()) and settings[0] != "remember":
                self._place()
                self._placed = True
        self.apply_theme()

    def _opacity(self) -> float:
        try:
            cfg = get_config()
            if cfg.get("solid_background", False):
                return 1.0
            return min(1.0, max(0.0, float(cfg.get("board_opacity", 0.4))))  # default 40 %
        except (TypeError, ValueError):
            return 1.0

    def _sync_translucency(self) -> bool:
        """Make the window see-through only when needed. Returns True if it changed.

        QtWebEngine paints its own surface, so QWidget.setWindowOpacity does nothing
        to the page. Instead the window + web view become transparent and the page
        fades just its background (CSS), which also keeps your ink fully solid.
        """
        want = self._opacity() < 0.999
        if want == self._translucent:
            return False
        self._translucent = want
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, want)
        self.web.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, want)
        self._apply_web_background()
        # Toggling a window flag twice forces Qt to recreate the native window, which
        # is required for the translucency attribute to take effect.
        self.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint, True)
        self.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint, False)
        return True

    def _apply_web_background(self) -> None:
        """AnkiWebView repaints its page background on theme changes; keep ours right."""
        if self._translucent:
            self.web.page().setBackgroundColor(QColor(0, 0, 0, 0))
            self.web.setStyleSheet("background: transparent;")
        else:
            dark = self._resolve_theme() == "dark"
            self.web.page().setBackgroundColor(QColor("#121212" if dark else "#ffffff"))
            self.web.setStyleSheet("")

    def apply_theme(self) -> None:
        c = PALETTE[self._resolve_theme()]
        self.setStyleSheet(f"#{GEOM_KEY}{{background:{c['bd']};}}")
        self.bar.restyle(c)
        self._apply_web_background()
        self._run(f"ankiBridge.setTheme({json.dumps(self._resolve_theme())})")

    # ------------------------------------------------------------------
    # Python -> JS (queued until the page has finished booting)
    # ------------------------------------------------------------------
    def _run(self, js: str, callback: Optional[Callable[[Any], None]] = None) -> None:
        if not self._ready:
            self._queue.append((js, callback))
            return
        if callback:
            self.web.evalWithCallback(js, callback)
        else:
            self.web.eval(js)

    def _flush_queue(self) -> None:
        queued, self._queue = self._queue, []
        for js, callback in queued:
            self._run(js, callback)

    def clear(self) -> None:
        self._run("ankiBridge.clear()")

    # ------------------------------------------------------------------
    # JS -> Python
    # ------------------------------------------------------------------
    def _on_bridge_cmd(self, cmd: str) -> Any:
        if cmd == "calidraw:ready":
            self._ready = True
            self._flush_queue()
        elif cmd == "calidraw:hide":
            self.hide_panel()
        elif cmd.startswith("calidraw:toast:"):
            tooltip(cmd[len("calidraw:toast:"):], parent=self)
        elif cmd.startswith("calidraw:zen:"):
            self._set_zen(cmd.endswith(":1"))
        elif cmd.startswith("calidraw:favs:"):
            try:
                save_favorites(json.loads(cmd[len("calidraw:favs:"):]))
            except ValueError:
                pass
        elif cmd.startswith("calidraw:width:"):
            save_pen_width(cmd[len("calidraw:width:"):])
        elif cmd.startswith("calidraw:copy:"):
            copy_drawing(cmd[len("calidraw:copy:"):], self)
        elif cmd == f"calidraw:paste:{self._session}":
            session = self._session
            paste_strokes(self, lambda groups: self._run(f"ankiBridge.paste({session},{groups})"))
        elif cmd.startswith("calidraw:save:"):
            self._save_drawing(cmd[len("calidraw:save:"):])
        return None

    # ------------------------------------------------------------------
    # Frameless-window resizing (the EDGE-px frame around the web view)
    # ------------------------------------------------------------------
    def set_snapped_frame(self, snapped: bool) -> None:
        for strip in self._resize_strips:
            strip.setVisible(not snapped)
        if windows_snap:
            windows_snap.square_corners(int(self.winId()), snapped)

    def _edges_at(self, pos: QPoint) -> Qt.Edge | None:
        if self.isMaximized():
            return None
        horizontal = vertical = None
        if pos.x() < EDGE:
            horizontal = Qt.Edge.LeftEdge
        elif pos.x() >= self.width() - EDGE:
            horizontal = Qt.Edge.RightEdge
        if pos.y() < EDGE:
            vertical = Qt.Edge.TopEdge
        elif pos.y() >= self.height() - EDGE:
            vertical = Qt.Edge.BottomEdge
        return horizontal | vertical if horizontal and vertical else horizontal or vertical

    # ------------------------------------------------------------------
    # Show / hide / placement
    # ------------------------------------------------------------------
    def show_panel(self) -> None:
        self._attach_to_owner()
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        anchor_moved = (self._placement_settings[0] != "remember"
                        and self._placement_anchor != self._owner().frameGeometry())
        right_open = self._placement_settings[0] == "right_half" and not self.isVisible()
        if not self.isMaximized() and (not self._placed or right_open or (anchor_moved and not self.bar.is_snapped())):
            self._place()
            self._placed = True
        if self._target is None and self._current_cid is None and mw.reviewer.card:
            # Opened mid-card: don't let the redraw hooks treat it as a "new" card.
            self._current_cid = mw.reviewer.card.id
        self.show()
        self.bar.restore_snap()
        self.raise_()
        self.activateWindow()
        self.web.setFocus()

    def minimize_panel(self) -> None:
        self.showMinimized()
        self._return_focus()

    def toggle_maximized(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "bar"):
            self.bar.refresh_labels()
            if self.bar.is_snapped():
                QTimer.singleShot(0, self.bar.restore_snap)

    def hide_panel(self) -> None:
        if self.isVisible() and get_config().get("placement") == "remember":
            saveGeom(self, GEOM_KEY)
        self.hide()
        self._return_focus()

    # -- which card is the drawing for? ---------------------------------
    def show_for_reviewer(self) -> None:
        self._target = None
        self._run(f"ankiBridge.setSaveLabel({json.dumps('Save to card')})")
        self.show_panel()

    def show_for_editor(self, editor, note, field, drawing=None, scene="") -> None:
        self._open_target(EditorTarget(editor, note, field, drawing), scene)

    def show_review_drawing(self, card, note, drawing, scene) -> None:
        self._open_target(ReviewDrawingTarget(mw.col, card.id, note, drawing.field, drawing), scene)

    def _open_target(self, target, scene: str) -> None:
        if self._saving or self._switching:
            tooltip(tr("Wait for the current drawing operation to finish."), parent=self)
            return
        old = self._target
        if (old and old.editor is target.editor and old.current_note() is target.note
                and old.field == target.field and old.drawing == target.drawing):
            self.show_panel()
            return

        def open_session(dirty=False) -> None:
            self._switching = False
            if self._destroying or target.current_note() is None:
                return
            if dirty and not askUser(tr("Discard the unsaved changes to the drawing on the blackboard?"), parent=self, defaultno=True):
                self.show_panel()
                return
            if target.current_note() is None:
                return
            old_owner = self._owner()
            self._target = target
            self._session += 1
            if self._owner() is not old_owner:
                self._placed = False
            self.show_panel()
            image_format = target.drawing.filename.rsplit(".", 1)[-1] if target.drawing else None
            self._run(f"ankiBridge.beginSession({self._session},{json.dumps(scene)},{json.dumps(image_format)})")

        if old:
            self._switching = True
            self._run("ankiBridge.isDirty()", open_session)
        else:
            open_session()

    def restore_minimized_editor(self, editor, note) -> bool:
        target = self._target
        if not self.isMinimized() or target is None or target.editor is not editor or target.current_note() is not note:
            return False
        self.show_panel()
        return True

    def is_reviewer_target(self) -> bool:
        return self._target is None

    def _owner(self) -> QWidget:
        if self._target and self._target.current_note() is not None:
            return getattr(self._target.editor, "parentWindow", None) or mw
        return mw

    def _attach_to_owner(self) -> None:
        # Keep the board alive across editors, but let the native window manager
        # keep it above the editor that opened it instead of above every window.
        owner = self._owner()
        owner.winId()
        self.winId()
        handle, owner_handle = self.windowHandle(), owner.windowHandle()
        if handle.transientParent() is not owner_handle:
            handle.setTransientParent(owner_handle)

    def _return_focus(self) -> None:
        try:
            self._owner().activateWindow()
        except RuntimeError:  # editor window already destroyed
            mw.activateWindow()

    def _place(self) -> None:
        self.bar.clear_snap()
        cfg = get_config()
        placement = cfg.get("placement", DEFAULT_PLACEMENT)
        owner = self._owner()
        self._placement_anchor = owner.frameGeometry()
        screen = owner.screen() or QGuiApplication.primaryScreen()
        available = screen.availableGeometry()
        width = min(int(cfg.get("width", 620)), available.width())

        if placement == "right_half":
            if windows_snap:
                bounds = windows_snap.right_half(int(owner.winId()))
                if bounds is not None:
                    self.bar.snap_to(bounds, QSize(width, min(self.height(), available.height())))
                    return
            half = available.width() // 2
            self.setGeometry(available.x() + half, available.y(), available.width() - half, available.height())
            return

        if placement == "remember" and mw.pm.profile.get(f"{GEOM_KEY}Geom"):
            restoreGeom(self, GEOM_KEY)
            return

        if placement == "overlay":
            web = (getattr(self._target.editor, "web", None) if self._target else None) or mw.web
            overlay = QRect(web.mapToGlobal(QPoint(0, 0)), web.size()).intersected(available)
            if not overlay.isEmpty():
                self.setGeometry(overlay)
                return

        # "beside" (also the first-run fallback for "remember")
        frame = self._placement_anchor.intersected(available)
        if frame.isEmpty():
            frame = available
        left = frame.left() - available.left()
        right = available.right() - frame.right()
        use_right = right >= width or right >= left
        room = right if use_right else left
        if room >= min(350, width):
            width = min(width, room)
        else:
            width = min(width, max(350, available.width() // 2))
        if use_right:
            x = min(frame.right() + 1, available.right() - width + 1)
        else:
            x = max(available.left(), frame.left() - width)
        self.setGeometry(x, frame.top(), width, frame.height())

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        if not self._destroying:
            self.hide_panel()  # hide, don't destroy: the drawing survives
        event.accept()  # never block Anki from quitting

    # -- zen mode -----------------------------------------------------
    def toggle_zen(self) -> None:
        self._run("ankiBridge.toggleZen()")

    def _set_zen(self, hidden: bool) -> None:
        """The page entered/left 'tools hidden': hide the title bar too, and shift the
        drawing by its height so nothing jumps on screen."""
        if hidden == self._zen_hidden:
            return
        self._zen_hidden = hidden
        height = self.bar.height() or 28
        self.bar.setVisible(not hidden)
        self._run(f"ankiBridge.nudge({height if hidden else -height})")

    def destroy_for_good(self) -> None:
        if self._push_settings in DRAWING_SETTINGS_LISTENERS:
            DRAWING_SETTINGS_LISTENERS.remove(self._push_settings)
        self._destroying = True
        self.web.cleanup()
        self.close()
        self.deleteLater()

    # ------------------------------------------------------------------
    # Persistence modes (called from the reviewer hooks in __init__.py)
    # ------------------------------------------------------------------
    def on_new_card(self, card_id: int) -> None:
        """A question was shown. Same id => redraw of the same card; ignore."""
        if self._target is not None:  # drawing for the card editor: leave it alone
            return
        if card_id == self._current_cid:
            return
        previous, self._current_cid = self._current_cid, card_id
        mode = get_config().get("persistence", "clear_on_next")

        if mode == "clear_on_next":
            self.clear()
        elif mode == "per_card":
            if previous is not None:
                self._stash(previous)
            scene = self._scenes.get(card_id, "")
            self._run(f"ankiBridge.load({json.dumps(scene)})")
        # mode == "keep": do nothing

    def on_answered(self, card_id: int) -> None:
        """The user rated a card; the next one is about to be shown."""
        if self._target is not None:
            return
        mode = get_config().get("persistence", "clear_on_next")
        if mode == "per_card":
            self._stash(card_id)
            self.clear()
        elif mode == "clear_on_next":
            self.clear()
        self._current_cid = None

    def _stash(self, card_id: int) -> None:
        """Remember the canvas for ``card_id`` (JS calls run in order, so the
        dump always happens before any following clear/load)."""

        def store(serialized: Any) -> None:
            if serialized:
                self._scenes[card_id] = serialized
                while len(self._scenes) > MAX_STASHED_SCENES:
                    self._scenes.pop(next(iter(self._scenes)))
            else:
                self._scenes.pop(card_id, None)

        self._run("ankiBridge.dump()", store)

    # ------------------------------------------------------------------
    # Clipboard / card actions (thin wrappers around the module functions)
    # ------------------------------------------------------------------
    def _save_drawing(self, payload: str) -> None:
        if self._saving or self._destroying:
            return
        token = self._saving = object()
        target, session, col = self._target, self._session, mw.col

        def done(message: str, drawing: DrawingRef | None = None) -> None:
            if self._saving is not token or self._destroying:
                return
            self._saving = None
            if drawing is not None:
                target.field, target.drawing = drawing.field, drawing
            image_format = drawing.filename.rsplit(".", 1)[-1] if drawing else None
            self._run(f"ankiBridge.saved({session},{json.dumps(drawing is not None)},{json.dumps(image_format)})")
            if message:
                tooltip(tr(message), parent=self)

        if self._switching or col is None:
            done("The drawing target changed. Open the note again before saving.")
            return
        cfg = save_config()
        card = mw.reviewer.card if target is None and mw.state == "review" else None

        def prepared(future):
            if self._saving is not token or self._destroying:
                return
            try:
                data, width, whole = future.result()
                if mw.col is not col or self._session != session or self._target is not target:
                    done("The drawing target changed. Open the note again before saving.")
                    return
                self._insert_prepared(target, card, col, token, data, width, whole, cfg, done)
            except Exception as exc:
                done(tr("Could not save the drawing: {error}", error=tr(str(exc))))

        # Add mode owns an unsaved note on the GUI thread. Finish expensive
        # validation and compression first, then flush the latest field contents.
        mw.taskman.run_in_background(lambda: prepare_drawing(payload, session), prepared, uses_collection=False)

    def _insert_prepared(self, target, card, col, token, data, width, whole, cfg, done) -> None:
        def persist(note, field, old_html=None) -> None:
            ref = target.drawing if target else None
            nid = note.id
            result = None

            def write(current_col):
                nonlocal result
                if current_col is not col:
                    raise ValueError("The collection changed before the drawing was saved.")
                current = current_col.get_note(nid)
                if field not in current or (old_html is not None and current[field] != old_html):
                    raise ValueError("The note field changed while saving. Reopen the drawing and try again.")
                result = write_drawing(current_col, current, field, data, width, cfg, ref)
                return current_col.update_note(current)

            def saved(_changes=None) -> None:
                try:
                    if ref and ref.filename != result[1].filename:
                        queue_media_check(ref.filename)
                    visible_note = target.current_note() if target else None
                    if visible_note is not None and field in visible_note and visible_note[field] == old_html:
                        visible_note[field] = result[0]
                        if target.editor is not None:
                            target.editor.loadNote()
                    if isinstance(target, ReviewDrawingTarget) and visible_note is not None:
                        # CollectionOp marks the reviewer dirty after this success callback.
                        # Refresh the displayed question or answer even while the board has focus.
                        QTimer.singleShot(0, lambda: target.current_note() is not None and mw.reviewer.refresh_if_needed())
                finally:
                    done(tr('Drawing saved to "{field}".', field=field), result[1] if target and (whole or ref) else None)

            if nid:
                CollectionOp(parent=mw, op=write).success(saved).failure(
                    lambda exc: done(tr("Could not save the drawing: {error}", error=tr(str(exc))))
                ).run_in_background(initiator=target.editor if target else None)
            else:
                result = write_drawing(col, note, field, data, width, cfg, ref)
                # Add mode owns the unsaved note and persists it when Add is pressed.
                queue_media_check(result[1].filename, ref.filename if ref else "")
                if target:
                    target.editor.loadNote()
                done(tr('Drawing inserted into "{field}".', field=field), result[1] if whole or ref else None)

        if target is None:
            if card is None:
                done("No card is being reviewed.")
                return
            if mw.state != "review" or mw.reviewer.card is not card:
                done("The review card changed.")
                return
            note = card.note()
            field = choose_field(note, self)
            current_card = mw.reviewer.card
            if field and mw.col is col and mw.state == "review" and current_card and current_card.id == card.id:
                persist(note, field)
            else:
                done("" if not field else "The review card changed.")
            return

        if isinstance(target, ReviewDrawingTarget):
            note = target.current_note()
            if note is None or mw.col is not col:
                done("The review card changed.")
            else:
                persist(note, target.field, note[target.field])
            return

        def flushed() -> None:
            if self._saving is not token or self._destroying:
                return
            note = target.current_note()
            if note is None or mw.col is not col:
                done("The editor was closed or changed notes. Reopen the original note to save.")
                return
            try:
                field = target.field or choose_field(note, self)
                if not field:
                    done("")
                elif field not in note or target.current_note() is not note or mw.col is not col:
                    done("The note or target field changed.")
                else:
                    persist(note, field, note[field])
            except Exception as exc:
                done(tr("Could not save the drawing: {error}", error=tr(str(exc))))

        if target.current_note() is None:
            done("The editor was closed or changed notes. Reopen the original note to save.")
        else:
            flushed_flag = False

            def on_flushed() -> None:
                nonlocal flushed_flag
                flushed_flag = True
                flushed()

            try:
                target.editor.call_after_note_saved(on_flushed)
            except RuntimeError as exc:
                done(tr("Could not reach the editor: {error}", error=str(exc)))
            QTimer.singleShot(10000, lambda: None if flushed_flag else done("The editor did not respond. Try saving again."))


def choose_field(note, parent: Optional[QWidget] = None) -> Optional[str]:
    """Pick the field that receives the picture. Returns None if the user cancels."""
    names = note.keys()
    cfg = save_config()
    wanted = cfg["target_field"]
    if cfg["paste_mode"] == "field":
        if not wanted:
            return names[-1]
        if wanted in names:
            return wanted
        tooltip(tr('This note has no "{wanted}" field - please choose one.', wanted=wanted), parent=parent or mw)
    default = names.index(wanted) if wanted in names else len(names) - 1
    field, ok = QInputDialog.getItem(
        parent or mw, "Anki-Cali Draw Plus", tr("Add the drawing to which field?"), names, default, False
    )
    return field if ok else None


def _merge(old: str, html: str, position: str) -> str:
    if position == "replace" or not old.strip():
        return html
    return f"{html}<br>{old}" if position == "start" else f"{old}<br>{html}"


def prepare_drawing(payload: str, session: int) -> tuple[bytes, int, bool]:
    if len(payload) > MAX_PNG_BYTES * 4 // 3 + MAX_SVG_BYTES + 4096:
        raise ValueError("The drawing exceeds the maximum media size.")
    request = json.loads(payload)
    if request["session"] != session:
        raise ValueError("The drawing target changed. Open the note again before saving.")
    width, whole = request["width"], request["whole"]
    if type(width) is not int or not 1 <= width <= 16384 or type(whole) is not bool:
        raise ValueError("Invalid drawing size.")
    if "png" in request:
        png = base64.b64decode(request["png"], validate=True)
        data = embed_png_scene(png, request["strokes"], width)
    else:
        data = compact_svg(request["svg"].encode("utf-8"))
    return data, width, whole


def write_drawing(col, note, field, data, width, cfg, ref=None) -> tuple[str, DrawingRef]:
    filename = media_name(data)
    old = note[field]
    if ref:
        html = ref.replace(old, filename)
        previous = drawing_refs(field, old)
        matching = [r for r in previous if r.filename == ref.filename]
        position = previous.index(matching[ref.occurrence])
    else:
        image = _img_html(cfg["image_html"], filename, width)
        images = drawing_refs(field, image)
        if len(images) != 1 or images[0].filename != filename:
            raise ValueError('The image HTML template must insert one <img src="{filename}">.')
        html = _merge(old, image, cfg["insert_position"])
        position = 0 if cfg["insert_position"] in ("start", "replace") else -1
    saved_ref = drawing_refs(field, html)[position]
    if col.media.write_data(filename, data) != filename:
        raise ValueError("Anki could not keep the drawing media filename.")
    note[field] = html
    return html, saved_ref
