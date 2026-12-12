"""Local bitmap previews for large Plus SVGs in Anki's note editor."""
from __future__ import annotations

import json
import math
import os
import re
import time
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from aqt import mw
from aqt.editor import Editor
from aqt.qt import QBuffer, QImageReader, QIODevice, QSize

from .drawing_media import MAX_SVG_BYTES, standalone_svg

_RELATIVE_CACHE = "user_files/editor-previews-v1"
_SVG_NAME = re.compile(r"cali-plus-[a-f0-9]{32}\.svg")
_EXPORTS = _RELATIVE_CACHE + r"/cali-plus-[a-f0-9]{32}\.svg\.png"
_MIN_BYTES = 192 * 1024
_MAX_CACHE_BYTES = 64 * 1024 * 1024
_cache_lock = Lock()
_COMMAND = "caliplus:editor-previews:"


def register_exports() -> None:
    mw.addonManager.setWebExports(__name__, _EXPORTS)


def _preview_prefix() -> str:
    package = mw.addonManager.addonFromModule(__name__)
    return f"{mw.serverURL()}_addons/{package}/{_RELATIVE_CACHE}/"


def original_svg_url(url: str) -> str | None:
    path = url.removeprefix(_preview_prefix())
    if path != url and path.endswith(".png") and _SVG_NAME.fullmatch(path[:-4]):
        return path[:-4]
    return None


def _render_svg(source: Path, destination: Path) -> None:
    with source.open("rb") as handle:
        svg = handle.read(MAX_SVG_BYTES + 1)
    root = standalone_svg(svg)
    width, height = int(root.attrib["width"]), int(root.attrib["height"])
    scale = min(1, 1440 / width, 8192 / height, math.sqrt(6_000_000 / (width * height)))

    buffer = QBuffer()
    buffer.setData(svg)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, b"svg")
    reader.setScaledSize(QSize(max(1, round(width * scale)), max(1, round(height * scale))))
    image = reader.read()
    if image.isNull():
        return
    with NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        if image.save(str(temporary), "PNG"):
            os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def _trim(directory: Path) -> None:
    cached = []
    for path in directory.glob("*.svg.png"):
        stat = path.stat()
        cached.append((stat.st_mtime, stat.st_size, path))
    size = 0
    for _, nbytes, path in sorted(cached, reverse=True):
        size += nbytes
        if size > _MAX_CACHE_BYTES:
            path.unlink(missing_ok=True)


def _previews(media: Path, directory: Path, names: list[str]) -> list[str]:
    available = []
    added = False
    with _cache_lock:
        for name in names:
            source = media / name
            destination = directory / f"{name}.png"
            try:
                if source.stat().st_size < _MIN_BYTES:
                    continue
                try:
                    cached = destination.stat()
                except FileNotFoundError:
                    directory.mkdir(parents=True, exist_ok=True)
                    _render_svg(source, destination)
                    if not destination.is_file():
                        continue
                    added = True
                else:
                    if time.time() - cached.st_mtime > 3600:
                        os.utime(destination)
                available.append(name)
            except (OSError, ValueError):
                continue
        if not added:
            return available
        try:
            _trim(directory)
        except OSError:
            pass
    return [name for name in available if (directory / f"{name}.png").is_file()]


@cache
def _script() -> str:
    return (Path(__file__).with_name("web") / "editor-preview.js").read_text(encoding="utf-8")


def install_in_editor(editor) -> None:
    if editor.web is not None:
        editor.web.eval(_script())


def on_editor_preview(handled, message, context):
    if not message.startswith(_COMMAND) or not isinstance(context, Editor):
        return handled
    col, web = mw.col, context.web
    if col is None or web is None or len(message) > 4096:
        return (True, None)
    try:
        names = json.loads(message[len(_COMMAND):])
    except (ValueError, RecursionError):
        return (True, None)
    if (not isinstance(names, list) or len(names) > 32
            or any(not isinstance(name, str) or not _SVG_NAME.fullmatch(name) for name in names)):
        return (True, None)
    names = list(dict.fromkeys(names))
    directory = Path(__file__).parent / _RELATIVE_CACHE
    media, prefix = Path(col.media.dir()), _preview_prefix()

    def finished(future):
        if mw.col is col and context.web is web:
            urls = {name: f"{prefix}{name}.png" for name in future.result()}
            web.eval(f"window.caliPlusEditorPreviews?.show({json.dumps(urls)}, {json.dumps(names)})")

    mw.taskman.run_in_background(lambda: _previews(media, directory, names), finished, uses_collection=False)
    return (True, None)
