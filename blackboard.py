"""Anki-Cali Draw blackboard window.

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
import html as _html
import json
import math
import os
import re
import struct
import time
import zlib
from typing import Any, Callable, Optional
from urllib.parse import unquote

from aqt import mw
from aqt.operations.note import update_note
from aqt.qt import (
    QApplication,
    QHBoxLayout,
    QColor,
    QEvent,
    QImage,
    QFileDialog,
    QMarginsF,
    QPageSize,
    QPainter,
    QPdfWriter,
    QRectF,
    QSizeF,
    QTimer,
    QObject,
    QInputDialog,
    QLabel,
    QToolButton,
    QGuiApplication,
    QKeySequence,
    QPoint,
    QRect,
    QShortcut,
    Qt,
    QVBoxLayout,
    QWidget,
)
from aqt.theme import theme_manager
from aqt.utils import restoreGeom, saveGeom, tooltip
from aqt.webview import AnkiWebView


ADDON = mw.addonManager.addonFromModule(__name__)
GEOM_KEY = "caliDrawBoard"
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
    "image_html": '<img src="{filename}" width="{width}">',  # {width} = size on the card in px
    "export_scale": 1,
    "export_dark_mode": False,
    "export_background": True,
}


def get_config() -> dict:
    return mw.addonManager.getConfig(ADDON) or {}


def config_width(cfg: Optional[dict] = None) -> int:
    """The Grimoire width from the settings, kept in a sane range (a hand-edited value must not crash it)."""
    try:
        return max(300, min(4000, int(float((cfg or get_config()).get("width", 620)))))
    except (TypeError, ValueError):
        return 620


_LEGACY_IMAGE_HTML = '<img src="{filename}">'


def save_config() -> dict:
    """The ``save_to_card`` section merged over defaults (user may omit keys)."""
    cfg = {**DEFAULT_SAVE, **(get_config().get("save_to_card") or {})}
    if cfg["image_html"].strip() == _LEGACY_IMAGE_HTML:  # old default saved by earlier versions
        cfg["image_html"] = DEFAULT_SAVE["image_html"]
    return cfg


def _img_html(template: str, filename: str, width: Optional[int]) -> str:
    html = template.format(filename=filename, width=width or "")
    return html.replace(' width=""', "")  # no usable width: let the card decide


DEFAULT_FAVORITES = ["#e03131", "#1971c2", "#2f9e44", "#f08c00", "#9c36b5"]
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
FAVORITE_LISTENERS: list = []  # callables run after the favourite colours change (blackboard + overlay)


def get_favorites() -> list:
    """Always exactly five valid #rrggbb colours."""
    out = list(DEFAULT_FAVORITES)
    raw = get_config().get("favorite_colors") or []
    for i, c in enumerate(raw[:5]):
        if isinstance(c, str) and _HEX.match(c):
            out[i] = c.lower()
    return out


GRID_STYLES = ("none", "graph", "hlines", "vlines", "dots")


def grid_settings() -> dict:
    cfg = get_config()
    grid = cfg.get("grid", "none")
    return {"grid": grid if grid in GRID_STYLES else "none", "gridExport": bool(cfg.get("grid_export", False))}


def save_grid(data) -> None:
    """The page picked a grid: remember it (and keep other open windows in step)."""
    if not isinstance(data, dict):
        return
    cfg = dict(get_config())
    grid = data.get("grid")
    cfg["grid"] = grid if grid in GRID_STYLES else "none"
    cfg["grid_export"] = bool(data.get("gridExport"))
    mw.addonManager.writeConfig(ADDON, cfg)


def save_favorites(colors) -> list:
    out = list(DEFAULT_FAVORITES)
    for i, c in enumerate(list(colors)[:5]):
        if isinstance(c, str) and _HEX.match(c):
            out[i] = c.lower()
    cfg = dict(get_config())
    cfg["favorite_colors"] = out
    mw.addonManager.writeConfig(ADDON, cfg)
    for listener in list(FAVORITE_LISTENERS):
        try:
            listener()
        except Exception:  # a closed window must not break the others
            pass
    return out


LAYOUT_RESET_LISTENERS: list = []  # callables run when the bar layout is reset from Settings


def _clean_layout(raw) -> dict:
    """Bar layout from the pages, validated: {bar id: {x, y, s, pin, closed}}."""
    out: dict = {}
    if not isinstance(raw, dict):
        return out
    for bar_id, value in list(raw.items())[:12]:
        if not (isinstance(bar_id, str) and re.fullmatch(r"[a-z]{1,12}", bar_id) and isinstance(value, dict)):
            continue
        clean: dict = {}
        for key in ("x", "y"):
            v = value.get(key)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and -5000 <= v <= 20000:
                clean[key] = int(v)
        s = value.get("s")
        if isinstance(s, (int, float)) and not isinstance(s, bool):
            clean["s"] = round(max(0.5, min(2.5, float(s))), 2)
        for key in ("pin", "closed"):
            if value.get(key):
                clean[key] = 1
        if clean:
            out[bar_id] = clean
    return out


def get_bar_layout(kind: str) -> dict:
    """Saved position / size / pinned / closed state of each bar ('board' or 'annotate')."""
    raw = get_config().get("bar_layout")
    return _clean_layout(raw.get(kind)) if isinstance(raw, dict) else {}


def save_bar_layout(kind: str, layout) -> None:
    cfg = dict(get_config())
    existing = cfg.get("bar_layout")
    layouts = dict(existing) if isinstance(existing, dict) else {}
    layouts[kind] = _clean_layout(layout)
    cfg["bar_layout"] = layouts
    mw.addonManager.writeConfig(ADDON, cfg)


def reset_bar_layout() -> None:
    """Put every bar of the blackboard and of annotation mode back to its default place."""
    cfg = dict(get_config())
    cfg["bar_layout"] = {}
    mw.addonManager.writeConfig(ADDON, cfg)
    for listener in list(LAYOUT_RESET_LISTENERS):
        try:
            listener()
        except Exception:
            pass


def pressure_value() -> float:
    """0.0 = pressure sensitivity off, otherwise strength 0..1."""
    cfg = get_config()
    if not cfg.get("pressure_enabled", True):
        return 0.0
    try:
        return max(0.0, min(1.0, float(cfg.get("pressure_strength", 70)) / 100))
    except (TypeError, ValueError):
        return 0.7


def zen_mode() -> str:
    # key is "zen_style" (not the old "zen_mode") so that everyone gets the new default: hide while writing
    mode = get_config().get("zen_style", "writing")
    return mode if mode in ("off", "toggle", "writing") else "writing"


FINGER_MODES = ("auto", "pan", "draw")
CURSOR_STYLES = ("cross", "dot", "circle", "size", "arrow", "none")


def input_settings() -> dict:
    """Finger + pen cursor settings, validated, as the drawing pages expect them."""
    cfg = get_config()
    finger = cfg.get("finger_action", "auto")
    cursor = cfg.get("cursor_style", "cross")
    try:
        size = int(max(8, min(96, float(cfg.get("cursor_size", 24)))))
    except (TypeError, ValueError):
        size = 24
    return {
        "finger": finger if finger in FINGER_MODES else "auto",
        "cursor": cursor if cursor in CURSOR_STYLES else "cross",
        "cursorSize": size,
    }


# --------------------------------------------------------------------------
# Hotkeys: keyboard keys (also tablet buttons that send a key) and stylus / mouse buttons
# --------------------------------------------------------------------------
# (id, label, available in) - "b" = blackboard, "a" = annotation mode
ACTIONS = [
    ("tool:select", "Select / move tool", "ba"),
    ("tool:pen", "Pen", "ba"),
    ("tool:hl", "Highlighter", "ba"),
    ("tool:box", "Filled rectangle", "b"),
    ("tool:crop", "Crop a picture", "b"),
    ("rotate:left", "Turn the selection left", "b"),
    ("lock", "Lock / unlock the selected pictures", "b"),
    ("duplicate", "Duplicate the selection", "b"),
    ("rotate:right", "Turn the selection right", "b"),
    ("grimoire:front", "Picture to the front", "b"),
    ("tool:line", "Line", "ba"),
    ("tool:arrow", "Arrow", "ba"),
    ("tool:rect", "Rectangle", "ba"),
    ("tool:ellipse", "Ellipse", "ba"),
    ("tool:text", "Text", "ba"),
    ("tool:eraser", "Eraser", "ba"),
    ("tool:hand", "Pan", "b"),
    ("tool:last", "Back to the previous tool", "ba"),
    ("undo", "Undo", "ba"),
    ("redo", "Redo", "ba"),
    ("delete", "Delete the selection", "ba"),
    ("selectall", "Select everything", "ba"),
    ("deselect", "Deselect / close the colour spectrum", "ba"),
    ("clear", "Clear everything", "ba"),
    ("thicker", "Thicker", "ba"),
    ("thinner", "Thinner", "ba"),
    ("color:auto", "Default ink colour", "ba"),
    ("color:1", "Favourite colour 1", "ba"),
    ("color:2", "Favourite colour 2", "ba"),
    ("color:3", "Favourite colour 3", "ba"),
    ("color:4", "Favourite colour 4", "ba"),
    ("color:5", "Favourite colour 5", "ba"),
    ("picker", "Open / close the colour spectrum", "ba"),
    ("zoomin", "Zoom in", "b"),
    ("zoomout", "Zoom out", "b"),
    ("zoomreset", "Zoom to 1x", "b"),
    ("fit", "Fit the drawing in view", "b"),
    ("zen", "Zen mode (hide / show the tools)", "ba"),
    ("interact", "Switch between drawing and using the card", "a"),
    ("copy", "Copy", "ba"),
    ("save", "Save to card / insert into note", "b"),
    ("pdf", "Save as a PDF file", "b"),
    ("grid", "Grid paper: next style (off, squares, lines, dots)", "b"),
    ("grimoire:open", "Open pictures", "b"),
    ("grimoire:paste", "Paste a picture", "b"),
    ("close", "Close Grimoire / annotation mode", "ba"),
]
ACTION_IDS = {a[0] for a in ACTIONS}
# what a stylus button can do "while held" (everything else is done once when the button is pressed)
HOLD_TOOLS = ("pen", "hl", "line", "arrow", "rect", "box", "ellipse", "eraser", "hand")
# Defaults follow the list of keys Anki leaves free. Same digit = same tool everywhere (Alt + digit also works
# on the blackboard). Annotation mode lives inside Anki's review screen, so it only uses keys Anki does not use there.
_COLOURS = {"color:auto": ["Ctrl+Shift+0"], **{f"color:{i}": [f"Ctrl+Shift+{i}"] for i in range(1, 6)}}
DEFAULT_HOTKEYS = {
    "board": {
        "tool:pen": ["P", "1", "Alt+1"], "tool:line": ["L", "2", "Alt+2"], "tool:arrow": ["A", "3", "Alt+3"],
        "tool:rect": ["R", "4", "Alt+4"], "tool:ellipse": ["O", "5", "Alt+5"], "tool:eraser": ["E", "6", "Alt+6"],
        "tool:hand": ["H", "7", "Alt+7"], "tool:select": ["V", "8", "Alt+8"], "tool:text": ["T", "9", "Alt+9"],
        "tool:last": ["Q", "Alt+0"], "undo": ["Ctrl+Z", "Alt+U"], "redo": ["Ctrl+Y", "Ctrl+Shift+Z", "Alt+R"],
        "copy": ["Ctrl+C", "Alt+C"], "save": ["Ctrl+Shift+S", "Alt+S"], "selectall": ["Ctrl+A", "Alt+A"],
        "delete": ["Del", "Backspace", "Alt+D"], "deselect": ["Esc"], "clear": ["Alt+X"],
        "thicker": ["]"], "thinner": ["["], "picker": ["K"], **_COLOURS,
        "zoomin": ["+", "="], "zoomout": ["-"], "zoomreset": ["0", "Ctrl+0"], "fit": ["F"],
        "grimoire:open": ["Alt+I"], "grimoire:paste": ["Ctrl+V"], "close": ["Alt+Q"],  # Grimoire-only actions do nothing on the blackboard
        "tool:hl": ["Alt+H"], "tool:box": ["Alt+B"], "tool:crop": ["Alt+K"], "rotate:left": ["Alt+J"], "rotate:right": ["Alt+L"],
        "grimoire:front": ["Alt+F"], "lock": ["Alt+O"], "duplicate": ["Alt+V"],
        "pdf": ["Alt+P"], "grid": ["Alt+G"],
    },
    "annotate": {
        "tool:pen": ["Alt+1"], "tool:line": ["Alt+2"], "tool:arrow": ["Alt+3"], "tool:rect": ["Alt+4"],
        "tool:ellipse": ["Alt+5"], "tool:eraser": ["Alt+6"], "tool:hl": ["Alt+7"], "tool:select": ["Alt+8"],
        "tool:text": ["Alt+9"], "tool:last": ["Alt+0"], "undo": ["Alt+U"], "redo": ["Alt+R"], "copy": ["Alt+C"],
        "selectall": ["Alt+A"], "delete": ["Alt+D"], "clear": ["Alt+X"], "thicker": ["]"], "thinner": ["["],
        "picker": ["K"], **_COLOURS, "interact": ["Alt+I"], "close": ["Alt+Q"],
    },
}
PEN_INPUTS = [
    ("barrel", "Pen side button (lower)"),
    ("barrel2", "Pen side button (upper)"),
    ("eraser", "Pen eraser end (turned around)"),
    ("back", "Mouse / tablet \"back\" button"),
    ("forward", "Mouse / tablet \"forward\" button"),
]
DEFAULT_PEN_BUTTONS = {"board": {"eraser": "tool:eraser"}, "annotate": {"eraser": "tool:eraser"}}


def _ctx(kind: str) -> str:
    return "b" if kind == "board" else "a"


def actions_for(kind: str) -> list:
    return [a for a in ACTIONS if _ctx(kind) in a[2]]


def get_hotkeys(kind: str) -> dict:
    """{action: [key, ...]} for 'board' or 'annotate' (saved keys over the defaults; [] = no key)."""
    out = {k: list(v) for k, v in DEFAULT_HOTKEYS.get(kind, {}).items()}
    raw = get_config().get("hotkeys")
    raw = raw.get(kind) if isinstance(raw, dict) else None
    if isinstance(raw, dict):
        valid = {a[0] for a in actions_for(kind)}
        for action, keys in raw.items():
            if action not in valid:
                continue
            if isinstance(keys, str):
                keys = [keys] if keys else []
            if isinstance(keys, list):
                out[action] = [k for k in keys if isinstance(k, str) and 0 < len(k) <= 40][:4]
    return {a: k for a, k in out.items() if k}


def get_pen_buttons(kind: str) -> dict:
    """{input: action} for the stylus / mouse buttons ('none' = draw / do nothing as usual)."""
    out = dict(DEFAULT_PEN_BUTTONS.get(kind, {}))
    raw = get_config().get("pen_buttons")
    raw = raw.get(kind) if isinstance(raw, dict) else None
    if isinstance(raw, dict):
        valid = {a[0] for a in actions_for(kind)} - {"tool:last"}
        for name, _label in PEN_INPUTS:
            action = raw.get(name)
            if action == "none" or action in valid:
                out[name] = action
    return {k: v for k, v in out.items() if v and v != "none"}


def key_settings(kind: str) -> dict:
    return {"keys": get_hotkeys(kind), "penButtons": get_pen_buttons(kind)}


# --------------------------------------------------------------------------
# Reopening saved pictures: the drawing travels inside the PNG
# --------------------------------------------------------------------------
# Saved pictures get one extra PNG text chunk (iTXt, keyword "anki-cali-draw", zlib-compressed JSON of the
# drawing). Image viewers ignore it, Anki syncs the file byte for byte, so the drawing can be opened again on
# any computer. Nothing else is stored anywhere (no extra media files, no note fields).
_PNG_SIG = b"\x89PNG\r\n\x1a\n"
SCENE_KEY = b"anki-cali-draw"
_MAX_SCENE = 20 * 1024 * 1024


def _png_chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def _valid_scene(text: str) -> bool:
    try:
        data = json.loads(text)
    except ValueError:
        return False
    return isinstance(data, dict) and isinstance(data.get("els"), list)


def png_with_scene(png: bytes, scene: Optional[str]) -> bytes:
    """Return ``png`` with the drawing stored in it (unchanged if anything looks wrong)."""
    if not scene or not png.startswith(_PNG_SIG) or not _valid_scene(scene):
        return png
    end = png.rfind(b"IEND")
    if end < 12:
        return png
    body = SCENE_KEY + b"\x00" + b"\x01\x00" + b"\x00" + b"\x00" + zlib.compress(scene.encode("utf-8"), 9)
    pos = end - 4  # start of the IEND chunk (its length field)
    return png[:pos] + _png_chunk(b"iTXt", body) + png[pos:]


def scene_from_png(png: bytes) -> Optional[str]:
    """The drawing stored in a picture saved by this add-on, or None."""
    if not png.startswith(_PNG_SIG):
        return None
    i = len(_PNG_SIG)
    while i + 12 <= len(png):
        (length,) = struct.unpack(">I", png[i : i + 4])
        kind = png[i + 4 : i + 8]
        if kind == b"IEND":
            break
        body = png[i + 8 : i + 8 + length]
        if kind == b"iTXt" and body.startswith(SCENE_KEY + b"\x00"):
            rest = body[len(SCENE_KEY) + 1 :]
            if len(rest) < 2:
                return None
            compressed = rest[0] == 1
            rest = rest[2:]
            _lang, _, rest = rest.partition(b"\x00")
            _translated, _, text = rest.partition(b"\x00")
            try:
                raw = zlib.decompressobj().decompress(text, _MAX_SCENE) if compressed else text
                scene = raw.decode("utf-8")
            except (zlib.error, UnicodeDecodeError):
                return None
            return scene if _valid_scene(scene) else None
        i += 12 + length
    return None


def media_name(name: str) -> str:
    """A plain file name in the media folder (no folders, URL escapes decoded)."""
    return os.path.basename(unquote(name or "").replace("\\", "/"))


def scene_from_media(name: str) -> Optional[str]:
    """The drawing stored in a picture of the media folder, or None."""
    name = media_name(name)
    if not name.lower().endswith(".png") or mw.col is None:
        return None
    path = os.path.join(mw.col.media.dir(), name)
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > 50 * 1024 * 1024:
            return None
        with open(path, "rb") as f:
            return scene_from_png(f.read())
    except OSError:
        return None


_IMG_TAG = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_SRC_ATTR = re.compile(r"\bsrc\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.IGNORECASE)


def _src_of(tag: str):
    m = _SRC_ATTR.search(tag)
    if not m:
        return None, None
    group = 2 if m.group(2) is not None else 3 if m.group(3) is not None else 4
    return m, group


def has_image(field_html: str, name: str) -> bool:
    for tag in _IMG_TAG.findall(field_html or ""):
        m, g = _src_of(tag)
        if m and media_name(_html.unescape(m.group(g))) == name:
            return True
    return False


def swap_image(field_html: str, old: str, new: str, width: Optional[int]) -> str:
    """Point every <img> showing ``old`` at ``new`` (and update its width), keeping its other attributes."""

    def fix(match) -> str:
        tag = match.group(0)
        m, g = _src_of(tag)
        if not m or media_name(_html.unescape(m.group(g))) != old:
            return tag
        tag = tag[: m.start(g)] + _html.escape(new, quote=True) + tag[m.end(g) :]
        if width:
            tag = re.sub(
                r"(\bwidth\s*=\s*[\"']?)\d+(?:\.\d+)?", lambda w: w.group(1) + str(width), tag, count=1, flags=re.IGNORECASE
            )
        return tag

    return _IMG_TAG.sub(fix, field_html or "")


def _decode_scene(scene_b64: Optional[str]) -> Optional[str]:
    if not scene_b64:
        return None
    try:
        scene = base64.b64decode(scene_b64).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return None
    return scene if _valid_scene(scene) else None


_IMAGE_MAGIC = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"BM", "image/bmp"),
)
MAX_IMAGE_BYTES = 40 * 1024 * 1024
CLIPBOARD_IMAGE_TYPES = ("image/png", "image/jpeg", "image/gif", "image/webp", "image/bmp", "image/x-bmp")


def image_mime(data: bytes) -> Optional[str]:
    """The picture type from the first bytes of the file, or None."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    for magic, mime in _IMAGE_MAGIC:
        if data.startswith(magic):
            return mime
    return None


def _qbytes(value) -> bytes:
    if isinstance(value, (bytes, bytearray)):
        return bytes(value)
    return value.data() if hasattr(value, "data") else bytes(value)


class _ZoomFilter(QObject):
    """Ctrl + wheel and touchpad pinch reach the canvas as zoom (and never zoom the whole page).

    Replaces AnkiWebView.disable_zoom(), which swallowed Ctrl + wheel before the page could see it.
    Finger pinch on a touch screen is handled by the page itself (touch events pass through)."""

    def __init__(self, run: Callable[[str], None]) -> None:
        super().__init__()
        self._run = run

    def eventFilter(self, obj, ev) -> bool:  # noqa: N802
        try:
            kind = ev.type()
            if kind == QEvent.Type.Wheel and (ev.modifiers() & Qt.KeyboardModifier.ControlModifier):
                dy = ev.angleDelta().y()
                p = ev.position()
                if dy:
                    self._run(f"ankiBridge.zoomBy({math.exp(dy / 120 * 0.25):.5f},{p.x():.1f},{p.y():.1f})")
                return True
            if kind == QEvent.Type.NativeGesture:
                if ev.gestureType() == Qt.NativeGestureType.ZoomNativeGesture:
                    p = ev.position() if hasattr(ev, "position") else ev.localPos()
                    self._run(f"ankiBridge.zoomBy({max(0.2, 1 + ev.value()):.5f},{p.x():.1f},{p.y():.1f})")
                return True  # other native gestures (smart zoom, rotate...) must not zoom the page either
        except Exception:
            return False
        return False


def _event_pos(ev):
    """QMouseEvent position as a QPoint on both Qt5 and Qt6."""
    return ev.position().toPoint() if hasattr(ev, "position") else ev.pos()


class DragBar(QWidget):
    """Slim custom title bar for the frameless window: drag to move, X to hide."""

    def __init__(
        self, on_close: Callable[[], None], on_settings: Optional[Callable[[], None]] = None
    ) -> None:
        super().__init__()
        self.setObjectName("ankidrawBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(28)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 4, 0)
        lay.addWidget(QLabel("Grimoire"))  # QLabel ignores clicks -> they reach the bar
        lay.addStretch(1)
        if on_settings:
            gear = QToolButton()
            gear.setText("\u2699")
            gear.setAccessibleName("Anki-Cali Draw settings")
            gear.setCursor(Qt.CursorShape.PointingHandCursor)
            gear.clicked.connect(on_settings)
            lay.addWidget(gear)
        btn = QToolButton()
        btn.setText("\u2715")
        btn.setAccessibleName("Hide (your drawing is kept)")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(on_close)
        lay.addWidget(btn)

    def restyle(self, c: dict) -> None:
        self.setStyleSheet(
            f"#ankidrawBar{{background:{c['bar']};}}"
            f"QLabel{{color:{c['fg']};font-weight:600;font-size:12px;}}"
            f"QToolButton{{color:{c['fg']};border:none;padding:3px 9px;border-radius:6px;}}"
            "QToolButton:hover{background:rgba(127,127,127,.25);}"
        )

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle:
                handle.startSystemMove()  # native drag, works on Win/macOS/Linux


class BlackboardWindow(QWidget):
    KIND = "board"  # key for the saved bar layout, hotkeys and geometry
    PAGE_MODE = "board"
    ALWAYS_ASK = False
    GEOM = GEOM_KEY
    SHORTCUT = ("shortcut", "Ctrl+Shift+E")
    WINDOW_FLAGS = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint

    def __init__(
        self,
        on_toggle: Callable[[], None],
        on_settings: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(mw, self.WINDOW_FLAGS)
        self._on_toggle = on_toggle
        self._ready = False  # becomes True when the JS side says "calidraw:ready"
        self._queue: list[tuple[str, Optional[Callable]]] = []
        self._scenes: dict[int, str] = {}  # card id -> serialized elements (per_card mode)
        self._current_cid: Optional[int] = None
        self._placed = False
        self._destroying = False
        self._target = None  # (editor, field index) when opened from the card editor
        self._ontop = False
        self._translucent = False  # real see-through window (only when opacity < 100%)
        self._zen_hidden = False  # title bar hidden because the page is in zen mode
        self._editing: Optional[str] = None  # media file of a saved picture that was reopened for editing
        self._zoom_filter: Optional[_ZoomFilter] = None

        self.setObjectName(self.GEOM)
        self.setWindowTitle("Anki-Cali Draw")
        self.resize(config_width(), 640)

        self.web = AnkiWebView(parent=self, title="calidraw")
        # No web.disable_zoom(): it swallows Ctrl + wheel before the page sees it. _ZoomFilter (installed
        # when the page is ready) turns Ctrl + wheel and touchpad pinch into canvas zoom instead.
        self.web.set_bridge_command(self._on_bridge_cmd, self)
        try:
            self.web.loadFinished.connect(self._on_load_finished)
        except Exception:
            pass

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMouseTracking(True)  # for resize cursors on the frame
        self.bar = DragBar(self.hide_panel, on_settings)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(EDGE, EDGE, EDGE, EDGE)
        layout.setSpacing(0)
        layout.addWidget(self.bar)
        layout.addWidget(self.web)

        # Window-local copy of the toggle shortcut (main-window shortcuts do not
        # fire while this separate window has focus).
        self._shortcut = QShortcut(QKeySequence(), self)
        self._shortcut.activated.connect(self._on_toggle)
        self._zen_shortcut = QShortcut(QKeySequence(), self)
        self._zen_shortcut.activated.connect(self.toggle_zen)
        FAVORITE_LISTENERS.append(self._push_settings)
        LAYOUT_RESET_LISTENERS.append(self.reset_layout)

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
        s = save_config()
        try:
            scale = max(0.25, min(8.0, float(s["export_scale"])))
        except (TypeError, ValueError):
            scale = 1.0
        return {
            "opacity": self._opacity(),
            "pressure": pressure_value(),
            "zen": zen_mode(),
            "zenKey": get_config().get("zen_shortcut", "Alt+Z"),
            "favs": get_favorites(),
            **grid_settings(),
            "scale": scale,
            "exportDark": bool(s["export_dark_mode"]),
            "exportBackground": bool(s["export_background"]),
            **input_settings(),
            **key_settings("board"),
        }

    def _push_settings(self) -> None:
        """Settings changed: the page is loaded once, so tell it the new values."""
        self._run(f"ankiBridge.configure({json.dumps(self._js_settings())})")

    def _page_html(self) -> str:
        """Inline the settings and load the page with setHtml (no web server,
        no URL paths: nothing that can go 'Invalid path')."""
        settings = {"theme": self._resolve_theme(), "layout": get_bar_layout(self.KIND), "mode": self.PAGE_MODE, **self._js_settings()}
        web = os.path.join(os.path.dirname(__file__), "web")
        with open(os.path.join(web, "board.html"), encoding="utf-8") as f:
            html = f.read()
        with open(os.path.join(web, "core.js"), encoding="utf-8") as f:
            core = f.read()
        html = html.replace("/*SETTINGS*/", f"window.ANKI_SETTINGS = {json.dumps(settings)};")
        return html.replace("/*CORE*/", core)

    def apply_config(self) -> None:
        cfg = get_config()
        self._shortcut.setKey(QKeySequence(cfg.get(self.SHORTCUT[0], self.SHORTCUT[1])))
        self._zen_shortcut.setKey(QKeySequence(cfg.get("zen_shortcut", "Alt+Z")))
        self.setWindowOpacity(1.0)  # QtWebEngine ignores window opacity; fade the page instead
        was_visible = self.isVisible()
        if self._sync_translucency() and was_visible:
            self.show()  # the native window was recreated
        self._push_settings()
        self._placed = False  # placement/width may have changed: re-place on next show
        if self.isVisible() and cfg.get("placement") != "remember":
            self._place()  # ...and apply it right now if the window is open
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
        self.setStyleSheet(f"#{self.GEOM}{{background:{c['bd']};}}")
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
    def _page_ready(self) -> None:
        if not self._ready:
            self._ready = True
            self._install_zoom_filter()
            self._flush_queue()

    def _on_load_finished(self, ok: bool = True) -> None:
        """The page's script has run once the load finishes. Anki itself holds web.eval() calls until its
        bridge is connected, so queued calls are safe to hand over now even if "ready" got lost."""
        if ok:
            self._page_ready()

    def _on_bridge_cmd(self, cmd: str) -> Any:
        if cmd.startswith("calidraw:"):
            self._page_ready()  # any message proves the page is alive
        if cmd == "calidraw:ready":
            pass
        elif cmd == "calidraw:editdone":
            self._set_editing(None)
        elif cmd == "calidraw:hide":
            self.hide_panel()
        elif cmd.startswith("calidraw:toast:"):
            tooltip(cmd[len("calidraw:toast:"):], parent=self)
        elif cmd.startswith("calidraw:layout:"):
            try:
                save_bar_layout(self.KIND, json.loads(cmd[len("calidraw:layout:"):]))
            except ValueError:
                pass
        elif cmd.startswith("calidraw:zen:"):
            self._set_zen(cmd.endswith(":1"))
        elif cmd.startswith("calidraw:favs:"):
            try:
                save_favorites(json.loads(cmd[len("calidraw:favs:"):]))
            except ValueError:
                pass
        elif cmd.startswith("calidraw:grid:"):
            try:
                save_grid(json.loads(cmd[len("calidraw:grid:"):]))
            except ValueError:
                pass
        elif cmd.startswith("calidraw:pdf:"):
            width, _, data = cmd[len("calidraw:pdf:"):].partition(":")
            self._save_pdf(data.partition(":")[0], int(width) if width.isdigit() else None)
        elif cmd.startswith("calidraw:copy:"):
            self._copy_png(cmd[len("calidraw:copy:"):].partition(":")[2])
        elif cmd.startswith("calidraw:save:"):
            width, _, rest = cmd[len("calidraw:save:"):].partition(":")
            data, _, scene_b64 = rest.partition(":")
            self._save_png_to_card(data, int(width) if width.isdigit() else None, _decode_scene(scene_b64))
        return None

    def _install_zoom_filter(self) -> None:
        if self._zoom_filter is not None:
            return
        try:
            proxy = self.web.focusProxy()
            if proxy is not None:
                self._zoom_filter = _ZoomFilter(lambda js: self._run(js))
                proxy.installEventFilter(self._zoom_filter)
        except Exception:  # never let this break the board
            self._zoom_filter = None

    # -- reopening a saved picture --------------------------------------
    def _save_label(self) -> str:
        if self._editing:
            return "Update drawing"
        return "Insert into note" if self._target is not None else "Save to card"

    def _set_editing(self, filename: Optional[str]) -> None:
        self._editing = filename
        self._run(f"ankiBridge.setEditing({json.dumps(bool(filename))})")
        self._run(f"ankiBridge.setSaveLabel({json.dumps(self._save_label())})")

    def edit_drawing(self, filename: str, scene: str) -> None:
        """Load a picture's drawing; Save then replaces that picture in the note.
        Call show_for_reviewer / show_for_editor first."""
        self._run(f"ankiBridge.editDrawing({json.dumps(scene)})")
        self._set_editing(media_name(filename))

    # ------------------------------------------------------------------
    # Frameless-window resizing (the EDGE-px frame around the web view)
    # ------------------------------------------------------------------
    def _edges_at(self, pos) -> list:
        edges = []
        if pos.x() < EDGE:
            edges.append(Qt.Edge.LeftEdge)
        elif pos.x() > self.width() - EDGE:
            edges.append(Qt.Edge.RightEdge)
        if pos.y() < EDGE:
            edges.append(Qt.Edge.TopEdge)
        elif pos.y() > self.height() - EDGE:
            edges.append(Qt.Edge.BottomEdge)
        return edges

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        e = self._edges_at(_event_pos(ev))
        if len(e) == 2:
            diag = (Qt.Edge.LeftEdge in e and Qt.Edge.TopEdge in e) or (
                Qt.Edge.RightEdge in e and Qt.Edge.BottomEdge in e
            )
            cur = Qt.CursorShape.SizeFDiagCursor if diag else Qt.CursorShape.SizeBDiagCursor
        elif e:
            horiz = e[0] in (Qt.Edge.LeftEdge, Qt.Edge.RightEdge)
            cur = Qt.CursorShape.SizeHorCursor if horiz else Qt.CursorShape.SizeVerCursor
        else:
            cur = Qt.CursorShape.ArrowCursor
        self.setCursor(cur)

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        edges = self._edges_at(_event_pos(ev))
        handle = self.windowHandle()
        if edges and handle and ev.button() == Qt.MouseButton.LeftButton:
            combined = edges[0]
            for extra in edges[1:]:
                combined |= extra
            handle.startSystemResize(combined)

    # ------------------------------------------------------------------
    # Show / hide / placement
    # ------------------------------------------------------------------
    def show_panel(self) -> None:
        if not self._placed:
            self._place()
            self._placed = True
        if self._target is None and self._current_cid is None and mw.state == "review" and mw.reviewer.card:
            # Opened mid-card: don't let the redraw hooks treat it as a "new" card.
            self._current_cid = mw.reviewer.card.id
        self.show()
        self.raise_()
        self.activateWindow()
        self.web.setFocus()

    def hide_panel(self) -> None:
        if self.isVisible() and get_config().get("placement") == "remember":
            saveGeom(self, self.GEOM)
        self.hide()
        self._return_focus()

    # -- which card is the drawing for? ---------------------------------
    def show_for_reviewer(self) -> None:
        self._target = None
        self._set_on_top(False)
        self._set_editing(None)
        self.show_panel()

    def show_for_editor(self, editor) -> None:
        """Open for the Add / Edit / Browser editor: Save inserts into that note."""
        self._target = (editor, getattr(editor, "currentField", None))
        self._current_cid = None
        self._set_on_top(True)  # the editor is another top-level window
        self._set_editing(None)
        self.show_panel()

    def is_reviewer_target(self) -> bool:
        return self._target is None

    def _set_on_top(self, on: bool) -> None:
        if on != self._ontop:
            self._ontop = on
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)  # hides; show_panel re-shows

    def _return_focus(self) -> None:
        win = getattr(self._target[0], "parentWindow", None) if self._target else None
        try:
            (win or mw).activateWindow()
        except RuntimeError:  # editor window already destroyed
            mw.activateWindow()

    def _place(self) -> None:
        cfg = get_config()
        placement = cfg.get("placement", "beside")
        width = config_width(cfg)

        if placement == "remember" and mw.pm.profile.get(f"{self.GEOM}Geom"):
            restoreGeom(self, self.GEOM)
            return

        if placement == "overlay":
            self.setGeometry(QRect(mw.web.mapToGlobal(QPoint(0, 0)), mw.web.size()))
            return

        # "beside" (also the first-run fallback for "remember")
        frame = mw.frameGeometry()
        screen = mw.screen() or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry()
        if avail.right() - frame.right() >= width:
            x = frame.right() + 1
        else:  # not enough room: cover the right edge of Anki instead
            x = max(avail.left(), frame.right() - width + 1)
        self.setGeometry(x, frame.top(), width, frame.height())

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        if not self._destroying:
            self.hide_panel()  # hide, don't destroy: the drawing survives
        event.accept()  # never block Anki from quitting

    def reset_layout(self) -> None:
        self._run("ankiBridge.resetLayout()")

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
        if self._push_settings in FAVORITE_LISTENERS:
            FAVORITE_LISTENERS.remove(self._push_settings)
        if self.reset_layout in LAYOUT_RESET_LISTENERS:
            LAYOUT_RESET_LISTENERS.remove(self.reset_layout)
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
        if self._editing:  # a reopened picture belongs to the previous card
            self._set_editing(None)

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
    def _copy_png(self, b64: str) -> None:
        copy_png(b64, self)

    def _save_pdf(self, b64: str, width: Optional[int] = None) -> None:
        def ask() -> None:
            start = mw.pm.profile.get("caliDrawPdfDir") or os.path.expanduser("~")
            path, _ = QFileDialog.getSaveFileName(
                self, "Save as PDF", os.path.join(start, f"grimoire-{time.strftime('%Y-%m-%d-%H%M')}.pdf"), "PDF (*.pdf)"
            )
            if not path:
                return
            if not path.lower().endswith(".pdf"):
                path += ".pdf"
            mw.pm.profile["caliDrawPdfDir"] = os.path.dirname(path)
            if write_pdf(base64.b64decode(b64), path, width):
                tooltip(f"Saved {os.path.basename(path)}", parent=self)
            else:
                tooltip("The PDF could not be written.", parent=self)

        QTimer.singleShot(0, ask)  # the file dialog runs after the page's call has returned

    def _save_png_to_card(self, b64: str, width: Optional[int] = None, scene: Optional[str] = None) -> None:
        def updated(new_name: str) -> None:  # the note now shows the new file: the next Update replaces that one
            if self._editing:
                self._editing = new_name

        if self._target is not None:
            save_png_to_editor(
                b64, self._target[0], self._target[1], self, width, scene=scene, replace=self._editing,
                on_replaced=updated, ask=self.ALWAYS_ASK,
            )
        else:
            save_png_to_card(b64, self, width, scene=scene, replace=self._editing, on_replaced=updated, ask=self.ALWAYS_ASK)


def write_pdf(png: bytes, path: str, width: Optional[int] = None) -> bool:
    """One PDF page exactly the size of the drawing (``width`` = its size in CSS px, 96 per inch)."""
    image = QImage()
    if not image.loadFromData(png, "PNG") or image.isNull():
        return False
    w_px, h_px = image.width(), image.height()
    css_w = float(width or w_px)
    css_h = css_w * h_px / max(1, w_px)
    try:
        writer = QPdfWriter(path)
        writer.setPageSize(QPageSize(QSizeF(css_w * 25.4 / 96, css_h * 25.4 / 96), QPageSize.Unit.Millimeter))
        writer.setPageMargins(QMarginsF(0, 0, 0, 0))
        writer.setResolution(max(72, round(96 * w_px / css_w)))  # one image pixel per PDF dot: full sharpness
        writer.setTitle("Anki-Cali Draw - Grimoire")
        painter = QPainter(writer)
        try:
            painter.drawImage(QRectF(0, 0, writer.width(), writer.height()), image)
        finally:
            painter.end()
    except Exception:
        return False
    return os.path.isfile(path) and os.path.getsize(path) > 0


def copy_png(b64: str, parent: Optional[QWidget] = None) -> None:
    """Put a base64 PNG on the system clipboard as an image."""
    image = QImage()
    if not image.loadFromData(base64.b64decode(b64), "PNG"):
        tooltip("Could not copy the drawing.", parent=parent or mw)
        return
    QApplication.clipboard().setImage(image)
    tooltip("Drawing copied to clipboard.", parent=parent or mw)


def choose_field(note, parent: Optional[QWidget] = None, always_ask: bool = False, preferred: Optional[str] = None) -> Optional[str]:
    """Pick the field that receives the picture. Returns None if the user cancels.
    always_ask: show the question even when the settings name a field (Grimoire); preferred: pre-selected field."""
    names = note.keys()
    cfg = save_config()
    wanted = preferred if preferred in names else cfg["target_field"]
    if cfg["paste_mode"] == "field" and not always_ask:
        if not wanted:
            return names[-1]
        if wanted in names:
            return wanted
        tooltip(f'This note has no "{wanted}" field - please choose one.', parent=parent or mw)
    default = names.index(wanted) if wanted in names else len(names) - 1
    field, ok = QInputDialog.getItem(
        parent or mw, "Anki-Cali Draw", "Add the drawing to which field?", names, default, False
    )
    return field if ok else None


def _merge(old: str, html: str, position: str) -> str:
    if position == "replace" or not old.strip():
        return html
    return f"{html}<br>{old}" if position == "start" else f"{old}<br>{html}"


def _replace_in_note(note, old: str, data: bytes, width: Optional[int], prefix: str) -> Optional[tuple]:
    """Write the new picture and point the note's fields at it. Returns (new file, [fields]) or None
    if the old picture is no longer in the note. A new file name (not an overwrite) makes every
    device and every open card show the new version; the old file is left for Tools > Check Media."""
    names = [f for f in note.keys() if has_image(note[f], old)]
    if not names:
        return None
    filename = mw.col.media.write_data(f"{prefix}{int(time.time())}.png", data)
    for f in names:
        note[f] = swap_image(note[f], old, filename, width)
    return filename, names


def save_png_to_card(
    b64: str,
    parent: Optional[QWidget] = None,
    width: Optional[int] = None,
    scene: Optional[str] = None,
    replace: Optional[str] = None,
    on_replaced: Optional[Callable[[str], None]] = None,
    ask: bool = False,
) -> None:
    """Store a base64 PNG in the media folder and put it in a field of the current note.
    ``scene`` is stored inside the PNG; with ``replace`` (a media file name) the picture showing that
    file is updated instead of adding a new one."""
    parent = parent or mw
    card = mw.reviewer.card if mw.state == "review" else None
    if card is None:
        tooltip("No card is being reviewed.", parent=parent)
        return
    try:
        data = png_with_scene(base64.b64decode(b64), scene)
    except Exception:
        tooltip("Could not decode the exported image.", parent=parent)
        return
    note = card.note()
    if replace:
        done = _replace_in_note(note, replace, data, width, f"cali-draw-{card.id}-")
        if done:
            filename, names = done
            update_note(parent=mw, note=note).success(
                lambda _changes: tooltip(f'Drawing updated in "{", ".join(names)}".', parent=parent)
            ).run_in_background()
            if on_replaced:
                on_replaced(filename)
            return
        tooltip("The original picture is no longer in this note, so the drawing is added as a new picture.", parent=parent)
    field = choose_field(note, parent, always_ask=ask)
    if field is None:  # cancelled: nothing has been written yet
        return
    cfg = save_config()
    filename = mw.col.media.write_data(f"cali-draw-{card.id}-{int(time.time())}.png", data)
    html = _img_html(cfg["image_html"], filename, width)
    note[field] = _merge(note[field], html, cfg["insert_position"])
    update_note(parent=mw, note=note).success(
        lambda _changes: tooltip(f'Drawing added to "{field}".', parent=parent)
    ).run_in_background()


def save_png_to_editor(
    b64: str,
    editor,
    field_idx: Optional[int],
    parent: Optional[QWidget] = None,
    width: Optional[int] = None,
    scene: Optional[str] = None,
    replace: Optional[str] = None,
    on_replaced: Optional[Callable[[str], None]] = None,
    ask: bool = False,
) -> None:
    """Insert a base64 PNG into the note shown in a card editor (Add / Edit / Browser).
    ask: always ask for the field (the field being edited is pre-selected).

    Uses the field that was being edited when the blackboard was opened; if none was,
    the usual "ask / chosen field" setting decides.
    """
    parent = parent or mw
    if getattr(editor, "web", None) is None or getattr(editor, "note", None) is None:
        tooltip("The card editor was closed or has no note selected.", parent=parent)
        return
    try:
        data = png_with_scene(base64.b64decode(b64), scene)
    except Exception:
        tooltip("Could not decode the exported image.", parent=parent)
        return
    cfg = save_config()

    def insert() -> None:  # runs once the editor has flushed what you typed
        note = editor.note
        if note is None:
            return
        if replace:
            done = _replace_in_note(note, replace, data, width, "cali-draw-")
            if done:
                filename, changed = done
                editor.loadNote(focusTo=note.keys().index(changed[0]))
                if note.id:
                    update_note(parent=editor.widget, note=note).run_in_background()
                tooltip(f'Drawing updated in "{", ".join(changed)}".', parent=parent)
                if on_replaced:
                    on_replaced(filename)
                return
            tooltip("The original picture is no longer in this note, so the drawing is added as a new picture.", parent=parent)
        names = note.keys()
        if ask:
            chosen = choose_field(
                note, parent, always_ask=True,
                preferred=names[field_idx] if field_idx is not None and 0 <= field_idx < len(names) else None,
            )
            if chosen is None:
                return
            idx = names.index(chosen)
        elif field_idx is not None and 0 <= field_idx < len(names):
            idx = field_idx
        else:
            chosen = choose_field(note, parent)
            if chosen is None:
                return
            idx = names.index(chosen)
        field = names[idx]
        filename = mw.col.media.write_data(f"cali-draw-{int(time.time())}.png", data)
        html = _img_html(cfg["image_html"], filename, width)
        note[field] = _merge(note[field], html, cfg["insert_position"])
        editor.loadNote(focusTo=idx)  # show it in the editor
        if note.id:  # existing note (Edit / Browser): persist; Add dialog saves on "Add"
            update_note(parent=editor.widget, note=note).run_in_background()
        tooltip(f'Drawing added to "{field}".', parent=parent)

    editor.call_after_note_saved(insert)
