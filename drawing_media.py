"""The standalone SVG media format and field references used by Cali Draw Plus."""
from __future__ import annotations

import base64
import hashlib
import json
import re
import struct
import zlib
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree
from xml.parsers import expat

MEDIA_NAME = re.compile(r"cali-plus-[a-f0-9]{32}\.(?:svg|png)")
DRAWING_NAME = re.compile(r"(?:cali-plus-[a-f0-9]{32}\.(?:svg|png)|cali-draw-[0-9]+(?:-[a-f0-9]+)*\.png)")
MAX_SVG_BYTES = 24 * 1024 * 1024
MAX_PNG_BYTES = 50 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PNG_SCENE = b"anki-cali-draw\0"
SVG_NS = "{http://www.w3.org/2000/svg}"
DRAWING_DISPLAY_STYLE = "max-height: none"
DEFAULT_IMAGE_HTML = f'<img src="{{filename}}" width="{{width}}" style="{DRAWING_DISPLAY_STYLE}">'
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
_ATTR = re.compile(r"""\s+([^\s=/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?""")
_PLAIN_METADATA = re.compile(rb'<metadata id="cali-draw-plus">[^<]*</metadata>')
_COMPRESSED_ENCODING = "zlib-base64"
_XML_UNSAFE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _number(value, limit: float) -> bool:
    return type(value) in (int, float) and -limit <= value <= limit


def _pressure(value) -> bool:
    return type(value) in (int, float) and 0 <= value <= 1


def _decompress(data: bytes) -> bytes:
    reader = zlib.decompressobj()
    result = reader.decompress(data, MAX_SVG_BYTES + 1)
    if len(result) > MAX_SVG_BYTES or not reader.eof or reader.unused_data:
        raise ValueError("Invalid compressed drawing data.")
    return result


def _check_svg_size(svg: bytes) -> None:
    if len(svg) > MAX_SVG_BYTES or b"<!" in svg:
        raise ValueError("Drawing file is too large or invalid.")


def _svg_root(svg: bytes) -> ElementTree.Element:
    _check_svg_size(svg)
    try:
        return ElementTree.fromstring(svg.decode("utf-8"))
    except (ElementTree.ParseError, UnicodeError) as exc:
        raise ValueError("Could not read the embedded drawing data.") from exc


def _embedded_metadata(svg: bytes) -> ElementTree.Element:
    """Validate the entire XML stream without allocating a DOM for thousands of paths."""
    _check_svg_size(svg)
    parser = expat.ParserCreate(namespace_separator="}")
    depth = 0
    metadata = None
    text = []

    def start(tag, attrs):
        nonlocal depth, metadata
        depth += 1
        if depth == 1 and tag != SVG_NS[1:] + "svg":
            raise ValueError("Missing drawing data.")
        if depth == 2 and tag == SVG_NS[1:] + "metadata" and attrs.get("id") == "cali-draw-plus":
            metadata = ElementTree.Element(SVG_NS + "metadata", attrs)
            parser.CharacterDataHandler = text.append
        elif metadata is not None:
            raise ValueError("Invalid drawing metadata.")

    def end(_tag):
        nonlocal depth
        if metadata is not None and depth == 2:
            metadata.text = "".join(text)
            # Expat still checks the rest of the document for well-formedness.
            parser.CharacterDataHandler = parser.StartElementHandler = parser.EndElementHandler = None
        depth -= 1

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    try:
        parser.Parse(svg.decode("utf-8"), True)
    except (expat.ExpatError, UnicodeError) as exc:
        raise ValueError("Could not read the embedded drawing data.") from exc
    if metadata is None:
        raise ValueError("Missing drawing data.")
    return metadata


def load_scene(svg: bytes) -> str:
    """The editor receives only validated stroke data, never the SVG DOM."""
    return _serialize(_scene_model(_embedded_metadata(svg)))


def _scene_model(metadata: ElementTree.Element) -> list[dict]:
    try:
        payload = metadata.text or ""
        encoding = metadata.get("data-encoding")
        if encoding is not None:
            if encoding != _COMPRESSED_ENCODING:
                raise ValueError("Unsupported drawing metadata encoding.")
            payload = _decompress(base64.b64decode(payload, validate=True))
        document = json.loads(payload)
    except (ValueError, RecursionError, zlib.error) as exc:
        raise ValueError("Could not read the embedded drawing data.") from exc
    if not isinstance(document, dict) or type(document.get("version")) is not int or document["version"] != 1:
        raise ValueError("Unsupported drawing format version.")
    return _stroke_model(document.get("strokes"))


def _serialize(strokes: list[dict]) -> str:
    return json.dumps(strokes, separators=(",", ":"))


def _stroke_model(strokes) -> list[dict]:
    if not isinstance(strokes, list):
        raise ValueError("Invalid drawing stroke list.")
    for stroke in strokes:
        if not isinstance(stroke, dict) or stroke.get("t") not in ("pen", "poly", "line", "arrow", "rect", "ellipse", "text"):
            raise ValueError("Invalid stroke type.")
        kind, color, width, points = (stroke.get(k) for k in ("t", "c", "w", "p"))
        if not isinstance(color, str) or (color != "auto" and not _COLOR.fullmatch(color)):
            raise ValueError("Invalid stroke colour.")
        if kind == "text":
            content, size, angle = stroke.get("s"), stroke.get("fs"), stroke.get("a", 0)
            if (not isinstance(content, str) or not content.strip() or len(content) > 20000 or _XML_UNSAFE.search(content)
                    or not _number(size, 1e6) or size <= 0 or not _number(angle, 1e6)):
                raise ValueError("Invalid drawing text.")
        elif not _number(width, 1e8) or width <= 0:
            raise ValueError("Invalid stroke width.")
        if (any(k in stroke and type(stroke[k]) is not bool for k in ("pen", "hl", "closed", "f"))
                or (stroke.get("f") and not (kind in ("rect", "ellipse") or (kind == "poly" and stroke.get("closed"))))):
            raise ValueError("Invalid stroke flags.")
        if "ps" in stroke and (not _number(stroke["ps"], 1) or stroke["ps"] < 0):
            raise ValueError("Invalid pressure strength.")
        if (not isinstance(points, list) or not points or
                (kind not in ("pen", "poly") and len(points) != (1 if kind == "text" else 2))):
            raise ValueError("Invalid stroke point count.")
        max_components = 4 if kind == "pen" else 2
        for point in points:
            if (not isinstance(point, list) or not 2 <= len(point) <= max_components
                    or not _number(point[0], 1e9) or not _number(point[1], 1e9)
                    or (len(point) >= 3 and not _pressure(point[2]))
                    or (len(point) == 4 and not _pressure(point[3]))):
                raise ValueError("Invalid stroke coordinates or pressure.")
    # Keep the drawing model independent of any SVG or unknown JSON properties.
    keys = ("t", "c", "w", "p", "pen", "hl", "closed", "f", "ps", "s", "fs", "a")
    return [{key: s[key] for key in keys if key in s} for s in strokes]


def _png_chunks(png: bytes):
    if len(png) > MAX_PNG_BYTES or not png.startswith(PNG_SIGNATURE) or png[8:16] != b"\0\0\0\x0dIHDR":
        raise ValueError("Invalid drawing PNG.")
    width, height = struct.unpack_from(">II", png, 16) if len(png) >= 24 else (0, 0)
    if not (1 <= width <= 8192 and 1 <= height <= 8192 and width * height <= 50_000_000):
        raise ValueError("Invalid drawing size.")
    offset = len(PNG_SIGNATURE)
    while offset + 12 <= len(png):
        length, kind = struct.unpack_from(">I4s", png, offset)
        end = offset + 12 + length
        if end > len(png):
            break
        if kind == b"IEND":
            if length or end != len(png):
                break
            yield kind, offset, end
            return
        yield kind, offset, end
        offset = end
    raise ValueError("Invalid drawing PNG.")


def load_png_scene(png: bytes) -> tuple[int, str]:
    """Read original 1.8 PNGs and Plus PNGs without decoding the raster."""
    found = None
    for kind, start, end in _png_chunks(png):
        if kind != b"iTXt" or not png.startswith(_PNG_SCENE, start + 8, end - 4):
            continue
        if found is not None or zlib.crc32(png[start + 4:end - 4]) != struct.unpack_from(">I", png, end - 4)[0]:
            raise ValueError("Invalid drawing PNG.")
        body = png[start + 8 + len(_PNG_SCENE):end - 4]
        if len(body) < 4 or body[:2] not in (b"\x01\0", b"\0\0"):
            raise ValueError("Invalid drawing PNG.")
        parts = body[2:].split(b"\0", 2)
        if len(parts) != 3:
            raise ValueError("Invalid drawing PNG.")
        try:
            data = _decompress(parts[2]) if body[0] else parts[2]
            if len(data) > MAX_SVG_BYTES:
                raise ValueError("Invalid drawing PNG.")
            found = json.loads(data.decode("utf-8"))
        except (ValueError, RecursionError, zlib.error) as exc:
            raise ValueError("Could not read the embedded drawing data.") from exc
    if not isinstance(found, dict) or found.get("app") != "anki-cali-draw" or found.get("v") != 1:
        raise ValueError("This PNG does not contain editable Cali Draw strokes.")
    width = found.get("width", max(1, struct.unpack_from(">I", png, 16)[0] // 2))
    if type(width) is not int or not 1 <= width <= 16384:
        raise ValueError("Invalid drawing size.")
    strokes = found.get("els")
    if isinstance(strokes, list) and any(isinstance(stroke, dict) and stroke.get("t") == "img" for stroke in strokes):
        raise ValueError("This drawing contains picture layers. Open it in the original Anki-Cali Draw Grimoire.")
    return width, _serialize(_stroke_model(strokes))


def embed_png_scene(png: bytes, model: list, width: int) -> bytes:
    for kind, start, end in _png_chunks(png):
        if kind == b"iTXt" and png.startswith(_PNG_SCENE, start + 8, end - 4):
            raise ValueError("Invalid drawing PNG.")
        if kind == b"IEND":
            pos = start
    scene = json.dumps({"app": "anki-cali-draw", "v": 1, "width": width,
                        "els": _stroke_model(model)}, separators=(",", ":")).encode()
    if len(scene) > MAX_SVG_BYTES:
        raise ValueError("The drawing exceeds the maximum media size.")
    body = _PNG_SCENE + b"\x01\0\0\0" + zlib.compress(scene)
    chunk = b"iTXt" + body
    output = png[:pos] + struct.pack(">I", len(body)) + chunk + struct.pack(">I", zlib.crc32(chunk)) + png[pos:]
    if len(output) > MAX_PNG_BYTES:
        raise ValueError("The drawing exceeds the maximum media size.")
    return output


def compact_svg(svg: bytes) -> bytes:
    """Compress the editable scene and preserve the visible SVG bytes exactly."""
    return _compact_metadata(svg, _embedded_metadata(svg))


def _compact_metadata(svg: bytes, metadata: ElementTree.Element) -> bytes:
    _scene_model(metadata)
    plain = _PLAIN_METADATA.search(svg)
    if plain is None:
        return svg
    if not metadata.text:
        return svg
    compressed = base64.b64encode(zlib.compress(metadata.text.encode("utf-8")))
    replacement = b'<metadata id="cali-draw-plus" data-encoding="zlib-base64">' + compressed + b"</metadata>"
    if len(replacement) >= plain.end() - plain.start():
        return svg
    return svg[:plain.start()] + replacement + svg[plain.end():]


_SVG_NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", re.ASCII)
_SVG_PATH = re.compile(r"[MLQAZ\d.eE+\- ]+", re.ASCII)
_SVG_ROTATE = re.compile(r"rotate\(([-+\d.eE]+) ([-+\d.eE]+) ([-+\d.eE]+)\)", re.ASCII)
_TEXT_FONT = "Segoe UI, system-ui, -apple-system, Roboto, Helvetica Neue, Arial, sans-serif"
_SVG_COLOR = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")


def load_clipboard_svg(svg: bytes) -> tuple[int, str]:
    """Validate the restricted SVG written by scene.js before importing clipboard bytes."""
    root = standalone_svg(svg)
    return int(root.get("width")), _serialize(_scene_model(root[0]))


def compact_clipboard_svg(svg: bytes) -> tuple[int, bytes]:
    """Share the restricted DOM validation between import and compression."""
    root = standalone_svg(svg)
    return int(root.get("width")), _compact_metadata(svg, root[0])


def standalone_svg(svg: bytes) -> ElementTree.Element:
    """Check the visible document before rendering it in a native image reader."""
    if b"<?" in svg:
        raise ValueError("Invalid drawing on the clipboard.")
    root = _svg_root(svg)
    if root.tag != SVG_NS + "svg":
        raise ValueError("Invalid drawing on the clipboard.")
    children = [node.tag for node in root]
    if children not in ([SVG_NS + "metadata", SVG_NS + "g"],
                        [SVG_NS + "metadata", SVG_NS + "rect", SVG_NS + "g"]):
        raise ValueError("Invalid drawing on the clipboard.")
    def path(node):
        return node.tag == SVG_NS + "path" and len(node) == 0

    if root[0].get("id") != "cali-draw-plus":
        raise ValueError("Missing drawing data.")
    if any(len(node) for node in root[:-1]) or any(
        not path(node) and not (node.tag == SVG_NS + "text" and len(node) == 0)
        and not (node.tag == SVG_NS + "g" and len(node) and "stroke" in node.attrib and all(map(path, node)))
        for node in root[-1]
    ):
        raise ValueError("Invalid drawing on the clipboard.")
    for node in root.iter():
        if not node.tag.startswith(SVG_NS):
            raise ValueError("Invalid drawing on the clipboard.")
        tag = node.tag[len(SVG_NS):]
        if tag not in _CLIPBOARD_SVG_ATTRIBUTES:
            raise ValueError("Invalid drawing on the clipboard.")
        attributes = _CLIPBOARD_SVG_ATTRIBUTES[tag]
        if any(key not in attributes or not attributes[key](value) for key, value in node.attrib.items()):
            raise ValueError("Invalid drawing on the clipboard.")
    width = root.get("width", "")
    height = root.get("height", "")
    if any(not re.fullmatch(r"[1-9][0-9]{0,4}", size) or int(size) > 16384 for size in (width, height)):
        raise ValueError("Invalid drawing on the clipboard.")
    return root


def _svg_color(color: str) -> bool:
    return color == "none" or bool(_SVG_COLOR.fullmatch(color))


_CLIPBOARD_SVG_ATTRIBUTES = {
    "svg": {"width": _SVG_NUMBER.fullmatch, "height": _SVG_NUMBER.fullmatch,
            "viewBox": lambda value: len(value.split()) == 4 and all(map(_SVG_NUMBER.fullmatch, value.split()))},
    "metadata": {"id": lambda value: value == "cali-draw-plus", "data-encoding": lambda value: value == _COMPRESSED_ENCODING},
    "rect": {**dict.fromkeys(("x", "y", "width", "height"), _SVG_NUMBER.fullmatch), "fill": _svg_color},
    "g": {"fill": _svg_color, "stroke": _svg_color, "stroke-linecap": lambda value: value == "round",
          "stroke-linejoin": lambda value: value == "round"},
    "path": {"d": _SVG_PATH.fullmatch, "stroke": _svg_color, "fill": _svg_color,
             "stroke-width": _SVG_NUMBER.fullmatch, "opacity": _SVG_NUMBER.fullmatch},
    "text": {**dict.fromkeys(("x", "y", "font-size"), _SVG_NUMBER.fullmatch),
             "fill": _svg_color, "font-family": lambda value: value == _TEXT_FONT,
             "dominant-baseline": lambda value: value == "central",
             "transform": _SVG_ROTATE.fullmatch,
             "{http://www.w3.org/XML/1998/namespace}space": lambda value: value == "preserve"},
}


def read_svg(col, filename: str) -> bytes:
    if not MEDIA_NAME.fullmatch(filename) or not filename.endswith(".svg"):
        raise ValueError("This image is not an editable Cali Draw Plus file.")
    return _read_media(col, filename, MAX_SVG_BYTES)


def _read_media(col, filename: str, limit: int) -> bytes:
    if not DRAWING_NAME.fullmatch(filename):
        raise ValueError("This image is not an editable Cali Draw Plus file.")
    try:
        with (Path(col.media.dir()) / filename).open("rb") as media:
            return media.read(limit + 1)
    except OSError as exc:
        raise ValueError("Drawing media is missing. Sync media and try again.") from exc


def read_scene(col, filename: str) -> str:
    if filename.endswith(".png"):
        return load_png_scene(read_png(col, filename))[1]
    return load_scene(read_svg(col, filename))


def read_png(col, filename: str) -> bytes:
    if not filename.endswith(".png"):
        raise ValueError("Invalid drawing PNG.")
    return _read_media(col, filename, MAX_PNG_BYTES)


def media_name(data: bytes) -> str:
    extension = "png" if data.startswith(PNG_SIGNATURE) else "svg"
    return f"cali-plus-{hashlib.sha256(data).hexdigest()[:32]}.{extension}"


class _Images(HTMLParser):
    def __init__(self, html: str, media_url="") -> None:
        super().__init__(convert_charrefs=False)
        self.media_url = media_url
        self.files: list[tuple[str, int, int]] = []
        self.offsets = [0, *(m.end() for m in re.finditer("\n", html))]
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs) -> None:
        if tag != "img":
            return
        sources = [value for name, value in attrs if name == "src"]
        if len(sources) != 1 or not sources[0]:
            return
        filename = sources[0].removeprefix(self.media_url)
        if not DRAWING_NAME.fullmatch(filename):
            return
        line, column = self.getpos()
        start = self.offsets[line - 1] + column
        for attr in _ATTR.finditer(self.get_starttag_text(), 4):
            if attr[1].lower() == "src" and attr.lastindex > 1:
                lo, hi = attr.span(attr.lastindex)
                self.files.append((filename, start + lo, start + hi))
                return


@dataclass(frozen=True)
class DrawingRef:
    field: str
    filename: str
    occurrence: int
    repeated_field: str | None = None

    def replace(self, html: str, filename: str) -> str:
        matches = [(start, end) for name, start, end in _Images(html).files if name == self.filename]
        if self.repeated_field is None:
            valid = len(matches) == 1
        else:
            valid = html == self.repeated_field and self.occurrence < len(matches)
        if not valid:
            raise ValueError("The drawing reference changed. Reopen it from the note before saving.")
        start, end = matches[self.occurrence]
        return html[:start] + filename + html[end:]


def drawing_refs(field: str, html: str) -> list[DrawingRef]:
    files = [name for name, _, _ in _Images(html).files]
    totals, seen = {}, {}
    for name in files:
        totals[name] = totals.get(name, 0) + 1
    refs = []
    for name in files:
        occurrence = seen.get(name, 0)
        refs.append(DrawingRef(field, name, occurrence, html if totals[name] > 1 else None))
        seen[name] = occurrence + 1
    return refs


def clipboard_media_names(html: str, media_url: str) -> list[str]:
    """Match Plus media only, using a relative link or this collection's media URL."""
    return [name for name, _, _ in _Images(html, media_url).files]
