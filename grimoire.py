"""Grimoire: the drawing window (it replaced the old blackboard).

Everything the blackboard does (beside the card, opacity, per-card drawings, reopen and edit a saved
drawing, zen mode ...) plus pictures: open or paste as many as you like, then move, resize, turn, crop
and lock each one, and draw and write on and around them.

How a picture reaches the page: the file is copied into the add-on's own user_files/grimoire folder,
and Anki's built-in web server hands it to the page at /_addons/<add-on folder>/user_files/grimoire/<file>
(allowed by setWebExports below). If that fails, the file is sent as one data URL instead.
When the drawing is saved into a note, every picture is copied into the collection's media folder as
_cali-draw-pic-<hash>.<ext> (synced, kept by Check Media because of the leading underscore) and the drawing
stored inside the saved PNG points there, so "Edit this drawing" brings the pictures back on any device.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import time
from typing import Optional
from urllib.parse import quote

import hashlib
import re

from aqt import mw
from aqt.qt import QApplication, QFileDialog, QImage, QTimer
from aqt.utils import tooltip

from .blackboard import (
    ADDON,
    BlackboardWindow,
    media_name,
    MAX_IMAGE_BYTES,
    CLIPBOARD_IMAGE_TYPES,
    _qbytes,
    image_mime,
)

PHOTO_DIR = os.path.join(os.path.dirname(__file__), "user_files", "grimoire")
WEB_EXPORTS = r"user_files/grimoire/[^/]+\.(png|jpe?g|gif|webp|bmp)"
KEEP_FILES = 200
IMAGE_FILTER = "Pictures (*.png *.jpg *.jpeg *.gif *.webp *.bmp);;All files (*)"
EXT = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp", "image/bmp": "bmp"}


def register_web_exports() -> None:
    """Let Anki's web server hand out the stored pictures (nothing else of the add-on)."""
    try:
        mw.addonManager.setWebExports(__name__, WEB_EXPORTS)
    except Exception:  # very old Anki without web exports
        pass


def photo_url(filename: str) -> str:
    return f"/_addons/{quote(ADDON)}/user_files/grimoire/{quote(filename)}"


def _later(fn) -> None:
    """Run fn after the current web-bridge call returns (a file dialog opened inside that call can hang)."""
    try:
        QTimer.singleShot(0, fn)
    except Exception:
        fn()


MEDIA_PREFIX = "_cali-draw-pic-"
_ADDON_SRC = re.compile(r"^/_addons/[^?#]+/user_files/grimoire/([^/?#]+\.(?:png|jpe?g|gif|webp|bmp))$", re.I)
_MEDIA_SRC = re.compile(r"^/(" + re.escape(MEDIA_PREFIX) + r"[0-9a-f]+\.(?:png|jpe?g|gif|webp|bmp))$", re.I)
_DATA_SRC = re.compile(r"^data:image/(?:png|jpe?g|gif|webp|bmp);base64,", re.I)


def _read(path: str) -> Optional[bytes]:
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_IMAGE_BYTES + 1)
    except OSError:
        return None
    return data if image_mime(data) and len(data) <= MAX_IMAGE_BYTES else None


def picture_bytes(ref: str) -> Optional[bytes]:
    """The picture behind a stored name, a page address (/_addons/... or /_cali-draw-pic-...) or a data URL."""
    ref = ref or ""
    if _DATA_SRC.match(ref):
        try:
            data = base64.b64decode(ref.split(",", 1)[1])
        except ValueError:
            return None
        return data if image_mime(data) else None
    m = _MEDIA_SRC.match(ref)
    if m:
        if mw.col is None:
            return None
        return _read(os.path.join(mw.col.media.dir(), media_name(m.group(1))))
    m = _ADDON_SRC.match(ref)
    name = m.group(1) if m else ref
    if "/" in name or "\\" in name or name.startswith("."):
        return None
    return _read(os.path.join(PHOTO_DIR, media_name(name)))


def photo_data_url(ref: str) -> Optional[str]:
    """A picture as one data URL (fallback when the page cannot fetch it from Anki's server)."""
    data = picture_bytes(ref)
    if not data:
        return None
    return f"data:{image_mime(data)};base64," + base64.b64encode(data).decode("ascii")


def picture_to_media(src: str) -> Optional[str]:
    """Copy a picture into the media folder (once, named by its content); returns its page address."""
    if _MEDIA_SRC.match(src or ""):
        return src
    data = picture_bytes(src)
    if not data or mw.col is None:
        return None
    name = f"{MEDIA_PREFIX}{hashlib.sha1(data).hexdigest()[:20]}.{EXT[image_mime(data)]}"
    if not os.path.exists(os.path.join(mw.col.media.dir(), name)):
        name = mw.col.media.write_data(name, data)
    return "/" + name


def scene_for_note(scene: Optional[str]) -> Optional[str]:
    """The drawing as stored inside a saved picture: its pictures point at the media folder."""
    if not scene:
        return scene
    try:
        data = json.loads(scene)
    except ValueError:
        return scene
    els = data.get("els") if isinstance(data, dict) else None
    if not isinstance(els, list):
        return scene
    kept = []
    for e in els:
        if isinstance(e, dict) and e.get("t") == "img":
            src = picture_to_media(str(e.get("src", "")))
            if not src:
                continue  # a picture that cannot be stored is left out of the editable drawing
            e = dict(e, src=src)
        kept.append(e)
    data["els"] = kept
    return json.dumps(data, separators=(",", ":"))


def _new_name(ext: str) -> str:
    """A file name that is not taken yet (several pictures opened at once can share a millisecond)."""
    stamp = int(time.time() * 1000)
    while True:
        name = f"p{stamp}.{ext}"
        if not os.path.exists(os.path.join(PHOTO_DIR, name)):
            return name
        stamp += 1


def _prune(keep: int = KEEP_FILES) -> None:
    try:
        files = sorted(
            (os.path.join(PHOTO_DIR, f) for f in os.listdir(PHOTO_DIR)),
            key=lambda p: os.path.getmtime(p),
        )
        for old in files[:-keep]:
            os.remove(old)
    except OSError:
        pass


def store_bytes(data: bytes) -> Optional[str]:
    """Save picture bytes into the Grimoire folder. Returns the file name, or None."""
    if not data or len(data) > MAX_IMAGE_BYTES:
        return None
    os.makedirs(PHOTO_DIR, exist_ok=True)
    mime = image_mime(data)
    if mime:
        name = _new_name(EXT[mime])
        with open(os.path.join(PHOTO_DIR, name), "wb") as f:
            f.write(data)
        _prune()
        return name
    image = QImage()  # some other format Qt can read (tiff, ico ...): turn it into a PNG
    if image.loadFromData(data):
        return store_qimage(image)
    return None


def store_qimage(image) -> Optional[str]:
    if image is None or image.isNull():
        return None
    os.makedirs(PHOTO_DIR, exist_ok=True)
    name = _new_name("png")
    if not image.save(os.path.join(PHOTO_DIR, name), "PNG"):
        return None
    _prune()
    return name


def store_file(path: str) -> Optional[str]:
    try:
        if os.path.getsize(path) > MAX_IMAGE_BYTES:
            return None
        with open(path, "rb") as f:
            data = f.read(16)
        if image_mime(data):
            os.makedirs(PHOTO_DIR, exist_ok=True)
            name = _new_name(EXT[image_mime(data)])
            shutil.copyfile(path, os.path.join(PHOTO_DIR, name))
            _prune()
            return name
    except OSError:
        return None
    return store_qimage(QImage(path))


def store_clipboard_all() -> list:
    """Every picture on the clipboard: several copied picture files, or one picture."""
    md = QApplication.clipboard().mimeData()
    if md is None:
        return []
    try:
        files = [u.toLocalFile() for u in (md.urls() if md.hasUrls() else []) if u.isLocalFile()]
    except Exception:
        files = []
    if len(files) > 1:
        names = [n for n in (store_file(f) for f in files) if n]
        if names:
            return names
    one = store_clipboard()
    return [one] if one else []


def store_clipboard() -> Optional[str]:
    """A picture from the clipboard: raw picture data, a copied picture file, or Qt's own image."""
    md = QApplication.clipboard().mimeData()
    if md is None:
        return None
    for kind in CLIPBOARD_IMAGE_TYPES:
        try:
            if md.hasFormat(kind):
                name = store_bytes(_qbytes(md.data(kind)))
                if name:
                    return name
        except Exception:
            pass
    try:
        for url in md.urls() if md.hasUrls() else []:
            if url.isLocalFile():
                name = store_file(url.toLocalFile())
                if name:
                    return name
    except Exception:
        pass
    try:
        if md.hasImage():
            return store_qimage(QApplication.clipboard().image())
    except Exception:
        pass
    return None


class GrimoireWindow(BlackboardWindow):
    """The drawing window: the blackboard with pictures."""

    PAGE_MODE = "grimoire"
    ALWAYS_ASK = True  # Save always asks which field gets the picture

    def __init__(self, on_toggle, on_settings=None) -> None:
        super().__init__(on_toggle, on_settings)
        self.setWindowTitle("Anki-Cali Draw - Grimoire")

    def _save_png_to_card(self, b64: str, width: Optional[int] = None, scene: Optional[str] = None) -> None:
        # the drawing inside the saved PNG points at pictures in the media folder (synced, reopenable)
        _later(lambda: BlackboardWindow._save_png_to_card(self, b64, width, scene_for_note(scene)))

    # -- pictures --------------------------------------------------------
    def _on_bridge_cmd(self, cmd: str):
        if cmd.startswith("calidraw:"):
            self._page_ready()
        if cmd == "calidraw:grimoire:open":
            _later(self._open_file)
            return None
        if cmd == "calidraw:grimoire:paste":
            _later(self._paste)
            return None
        if cmd.startswith("calidraw:grimoire:inline:"):
            ref = cmd[len("calidraw:grimoire:inline:"):]
            url = photo_data_url(ref)
            if not url:
                tooltip("A picture could not be read.", parent=self)
            elif ref.startswith("/"):  # a picture already in the drawing: swap its address
                self._run(f"ankiBridge.swapSrc({json.dumps(ref)},{json.dumps(url)})")
            else:
                self._run(f"ankiBridge.setPhoto({json.dumps(url)})")
            return None
        return super()._on_bridge_cmd(cmd)

    def _open_file(self) -> None:
        start = mw.pm.profile.get("caliDrawGrimoireDir") or os.path.expanduser("~")
        paths, _ = QFileDialog.getOpenFileNames(self, "Open pictures", start, IMAGE_FILTER)
        if not paths:
            return
        mw.pm.profile["caliDrawGrimoireDir"] = os.path.dirname(paths[0])
        names = [store_file(p) for p in paths]
        bad = sum(1 for n in names if not n)
        if bad:
            tooltip(
                "That file is not a picture Anki-Cali Draw can open." if len(paths) == 1
                else f"{bad} of the files are not pictures Anki-Cali Draw can open.",
                parent=self,
            )
        for name in names:
            if name:
                self.set_photo(name)

    def _paste(self) -> None:
        names = store_clipboard_all()
        if not names:
            tooltip("There is no picture on the clipboard. Copy a picture first, or use Open picture.", parent=self)
            return
        for name in names:
            self.set_photo(name)

    def set_photo(self, filename: str) -> None:
        self._run(f"ankiBridge.setPhoto({json.dumps(photo_url(filename))},{json.dumps(filename)})")
