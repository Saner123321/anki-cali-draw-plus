"""Exercise the desktop add-on and its hosted update in a profile with no account."""
import json
import os
import shutil
import sys
import time
import traceback
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / ".anki-test"
if run_id := os.environ.get("CALI_PLUS_TEST_RUN"):
    if not run_id.replace("_", "").isalnum():
        raise ValueError("Invalid test directory")
    TEST = TEST / run_id
BASE = TEST / "desktop"
STAGE = sys.argv[1]
assert STAGE in ("write", "reopen", "preview", "update")
sys.path.insert(0, str(ROOT))
sys.argv = [sys.argv[0], "-b", str(BASE)]

import aqt
from aqt.profiles import ProfileManager
from aqt.qt import QEventLoop, QTimer
from aqt.webview import AnkiWebView

from build import build

BASE.mkdir(parents=True, exist_ok=True)
pm = ProfileManager(BASE)
pm.setupMeta()
pm.meta.update(defaultLang="en_US", firstRun=False)
pm.set_update_check(False)
if STAGE == "write":
    pm.create("Cali Plus Test")
pm.load("Cali Plus Test")
pm.profile.update(syncKey=None, autoSync=False)
pm.save()
pm.db.close()

target = BASE / "addons21" / "anki_cali_draw_plus"
target.mkdir(parents=True, exist_ok=True)
with ZipFile(build()) as archive:
    archive.extractall(target)
original = Path.home() / "AppData/Roaming/Anki2/addons21/1205964508"
if original.is_dir():
    shutil.copytree(original, BASE / "addons21/1205964508", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("meta.json", "__pycache__", "user_files"))
    original_mod = json.loads((original / "meta.json").read_bytes())["mod"]
    (BASE / "addons21/1205964508/meta.json").write_text(json.dumps({"mod": original_mod}))

aqt.AnkiApp.KEY = "Anki-Cali-Draw-Plus-Dev-20261126"


def pause(ms=30):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def until(get, label, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if result := get():
            return result
        pause()
    raise AssertionError(f"Timed out: {label}")


def js(web, source):
    out = []
    web.evalWithCallback(source, out.append)
    until(lambda: out, source[:90])
    return out[0]


def whole(button):
    return f"[...document.querySelectorAll('button')].find(b=>b.textContent==={json.dumps(button)}).click()"


class MemoryClipboard:
    data = None

    def setMimeData(self, mime):
        self.data = mime

    def mimeData(self, *args, **kwargs):
        return self.data


def board_key(board, key):
    js(board.web, f"dispatchEvent(new KeyboardEvent('keydown', {{key:'{key}', ctrlKey:true}}))")


def clipboard_roundtrip(mw, board, editor):
    from types import SimpleNamespace
    from unittest.mock import patch

    from aqt.qt import QMenu, QMimeData, QUrl
    from anki_cali_draw_plus import drawing_clipboard as clip
    from anki_cali_draw_plus.drawing_media import compact_svg, drawing_refs, load_clipboard_svg, read_scene

    # Two differently styled strokes including both versions of the stylus pressure.
    strokes = [
        {"t": "pen", "c": "#1971c2", "w": 2, "pen": True, "ps": .7, "p": [[30, 30, .2, .2], [50, 50, .3, .6]]},
        {"t": "pen", "c": "auto", "w": 10, "hl": True, "p": [[80, 70], [120, 70]]},
    ]
    js(board.web, f"ankiBridge.load({json.dumps(json.dumps(strokes))})")
    clipboard = MemoryClipboard()
    original_back = editor.note["Back"]
    with patch.object(clip, "_clipboard", return_value=clipboard), patch.object(editor.web, "_clipboard", return_value=clipboard):
        board_key(board, "c")
        mime = until(clipboard.mimeData, "editable clipboard after Ctrl+C")
        assert mime.hasFormat(clip.DRAWING_MIME) and mime.hasImage()
        svg = bytes(mime.data(clip.DRAWING_MIME))
        assert json.loads(load_clipboard_svg(svg)[1]) == strokes
        preview = mime.imageData()
        js(board.web, "ankiBridge.configure({paper: 'ruled'})")
        visible, pattern = js(board.web, """(() => {
          const s = getComputedStyle(document.getElementById('paper-rules'));
          return [s.display !== 'none', s.backgroundImage];
        })()""")
        assert visible and "linear-gradient" in pattern
        board_key(board, "c")
        ruled = until(lambda: current if (current := clipboard.mimeData()) is not mime else None, "copy with ruling visible")
        assert bytes(ruled.data(clip.DRAWING_MIME)) == svg and ruled.imageData() == preview
        clipboard.setMimeData(mime)
        js(board.web, "ankiBridge.configure({paper: 'plain'})")

        def scene():
            return json.loads(js(board.web, "ankiBridge.dump()") or "[]")

        before = scene()
        board_key(board, "v")
        pasted = until(lambda: data if len(data := scene()) == 4 else None, "independent strokes pasted on canvas")
        assert pasted[:2] == before and len({stroke["id"] for stroke in pasted}) == 4
        assert js(board.web, "document.querySelector('#acts button').textContent") == "Copy selection"
        dx, dy = (pasted[2]["p"][0][i] - strokes[0]["p"][0][i] for i in range(2))
        for stroke, duplicate in zip(strokes, pasted[2:]):
            assert {k: v for k, v in duplicate.items() if k not in ("p", "id")} == {k: v for k, v in stroke.items() if k != "p"}
            assert duplicate["p"] == [[x + dx, y + dy, *pressure] for x, y, *pressure in stroke["p"]]
        board_key(board, "c")
        selection = until(lambda: current if (current := clipboard.mimeData()) is not mime else None,
                          "only the selected strokes copied after pasting")
        assert json.loads(load_clipboard_svg(bytes(selection.data(clip.DRAWING_MIME)))[1]) == [
            {key: value for key, value in stroke.items() if key != "id"} for stroke in pasted[2:]
        ]
        clipboard.setMimeData(mime)
        board_key(board, "z")
        until(lambda: scene() == before, "undo only the pasted strokes")
        board_key(board, "y")
        until(lambda: scene() == pasted, "redo the pasted strokes")

        js(editor.web, "focusField(1)")
        editor.web.onPaste()
        filename = until(lambda: drawing_refs("Back", editor.note["Back"]), "editable SVG paste in the Anki field")[0].filename
        until(lambda: editor_image(editor.web, filename), "pasted SVG rendered in live editor")
        assert json.loads(read_scene(mw.col, filename)) == strokes

        url = mw.serverURL() + filename
        request = SimpleNamespace(mediaUrl=lambda: QUrl(url))
        menu = QMenu()
        with patch.object(editor.web, "lastContextMenuRequest", return_value=request):
            clip.editor_copy_action(editor.web, menu)
        clipboard.data = None
        assert [a.text() for a in menu.actions()] == ["Copy editable drawing"]
        menu.actions()[0].trigger()
        copied = until(clipboard.mimeData, "saved editor SVG copied through context menu")
        assert copied.hasImage() and bytes(copied.data(clip.DRAWING_MIME)) == compact_svg(svg)

        # Also support a selection copied from a rich-text field with a media URL.
        field_copy = QMimeData()
        field_copy.setHtml(f'<img src="{url}">')
        clipboard.setMimeData(field_copy)
        js(board.web, "ankiBridge.load('')")
        board_key(board, "v")
        assert len(until(scene, "editable strokes recovered from field HTML")) == 2
    editor.note["Back"] = original_back
    editor.loadNote(focusTo=1)
    js(board.web, "ankiBridge.load('[{\"t\":\"pen\",\"c\":\"auto\",\"w\":3,\"p\":[[25,30]]}]')")


def editor_image(web, filename):
    return js(web, """(() => {
      const name=""" + json.dumps(filename) + """;
      const find=root=>[...root.querySelectorAll('img')].some(i=>i.src.endsWith('/'+name)) ||
        [...root.querySelectorAll('*')].some(e=>e.shadowRoot && find(e.shadowRoot));
      return find(document);
    })()""")


def editor_raster_preview(mw):
    from types import SimpleNamespace
    from unittest.mock import patch

    from aqt.qt import QUrl
    from anki_cali_draw_plus.drawing_clipboard import context_drawing_name
    from anki_cali_draw_plus.drawing_media import DEFAULT_IMAGE_HTML, media_name, read_scene

    external = os.environ.get("CALI_PLUS_LONG_SVG")
    if external:
        data = Path(external).read_bytes()
    else:
        paths = "".join(f'<path d="M30 {i%2900}L790 {i%2890+1}" stroke="#001122" stroke-width="2"/>'
                        for i in range(8000))
        data = ('<svg xmlns="http://www.w3.org/2000/svg" width="925" height="3021" viewBox="0 0 925 3021">'
                '<metadata id="cali-draw-plus">{"version":1,"strokes":[{"t":"pen","c":"auto","w":2,"p":[[30,40]]}]}</metadata>'
                f'<g fill="none">{paths}</g></svg>').encode()
    col = mw.col
    filename = col.media.write_data(media_name(data), data)
    note = col.new_note(col.models.by_name("Basic"))
    note["Front"] = "Dense SVG preview test " + DEFAULT_IMAGE_HTML.format(filename=filename, width=300)
    note["Back"] = "Editor preview fixture"
    col.add_note(note, col.decks.id("Cali Plus Test"))
    browser = real_editor(col, note)
    try:
        web = browser.editor.web
        find = """const name=%s;
            const find=root=>[...root.querySelectorAll('img')].find(i=>i.src.endsWith('/'+name)) ||
              [...root.querySelectorAll('*')].flatMap(e=>e.shadowRoot ? [find(e.shadowRoot)] : []).find(Boolean);
            const img=find(document);""" % json.dumps(filename)
        def invoke(code):
            return js(web, f"(() => {{{find} if(!img)return null; {code}}})()")
        content = until(lambda: invoke("const value=getComputedStyle(img).content; return value.includes('.svg.png')&&value;"),
                        "editor displays the raster preview")
        assert invoke("return img.getAttribute('src').endsWith(name)&&img.getAttribute('width')==='300';")
        url = content[5:-2]
        until(lambda: invoke(f"return performance.getEntriesByName({json.dumps(url)}).length;"),
              "editor loaded the local preview")
        assert invoke("""
            img.scrollIntoView({block:'end'});
            img.scrollIntoView({block:'start'});
            return getComputedStyle(img).content.includes('.svg.png') && img.getBoundingClientRect().height > 400;
        """)
        with patch.object(web, "lastContextMenuRequest", return_value=SimpleNamespace(mediaUrl=lambda: QUrl(url))):
            assert context_drawing_name(web) == filename
        status = invoke("""
            const field=img.closest('[contenteditable]');
            if(!field)return false;
            field.focus();
            field.append(document.createTextNode(' Typing with preview active.'));
            field.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText'}));
            return true;
        """)
        assert status
        saved = []
        browser.editor.call_after_note_saved(lambda: saved.append(True))
        until(lambda: saved, "editor typing with the raster preview serialized")
        field = col.get_note(note.id)["Front"]
        assert "Typing with preview active." in field and filename in field and not any(
            marker in field for marker in ("editor-previews", ".svg.png", "content:url"))
        assert read_scene(col, filename)
        assert (Path(col.media.dir()) / filename).read_bytes() == data
        print(f"Editor preview: {len(data)} SVG bytes with {data.count(b'<path ')} paths; original reference and bytes retained")
    finally:
        browser.close()


def real_editor(col, note):
    browser = aqt.dialogs.open("Browser", aqt.mw)
    browser.search_for(f"nid:{note.id}")
    until(lambda: browser.editor.note and browser.editor.note.id == note.id, "Browser showing the note")
    until(lambda: js(browser.editor.web, "!!document.getElementById('caliplus_editor')"), "editor buttons render")
    assert js(browser.editor.web, """(() => {
      const old=document.getElementById('ankicali_editor');
      const reopen=document.getElementById('caliplus_edit');
      return old && getComputedStyle(old).display==='none' && reopen && getComputedStyle(reopen).display!=='none';
    })()"""), "only Plus drawing buttons should be visible in the editor"
    return browser


def native_wheel_zoom(board):
    from types import SimpleNamespace
    from unittest.mock import patch

    from aqt.qt import QApplication, QPoint, QPointF, Qt, QWheelEvent

    web = board.web
    target = web.focusProxy()
    assert target is not None
    zoom = "Number(document.getElementById('zlabel').textContent.replace('×', ''))"
    assert js(web, zoom) == 1
    x, y = js(web, """(() => {
        const r = document.getElementById('zslider').getBoundingClientRect();
        return [r.x + r.width / 2, r.y + r.height / 2];
    })()""")
    local = QPoint(int(x), int(y))

    def wheel(delta):
        event = QWheelEvent(QPointF(local), QPointF(target.mapToGlobal(local)), QPoint(), QPoint(0, delta),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.ControlModifier,
                            Qt.ScrollPhase.NoScrollPhase, False)
        # Set the modifier Anki reads separately from the event, without pressing a desktop key.
        with patch("aqt.utils.KeyboardModifiersPressed", return_value=SimpleNamespace(control=True)):
            QApplication.sendEvent(target, event)

    wheel(120)
    until(lambda: js(web, zoom) > 1, "native Ctrl+wheel zoom over the toolbar")
    assert web.zoomFactor() == 1, "wheel zoomed the web page instead of the canvas"
    wheel(-120)
    until(lambda: js(web, zoom) == 1, "native Ctrl+wheel zoom back out")

    from aqt.qt import QNativeGestureEvent, QPointingDevice

    pos = QPointF(local)
    gesture = QNativeGestureEvent(Qt.NativeGestureType.ZoomNativeGesture, QPointingDevice.primaryPointingDevice(),
                                  2, pos, pos, QPointF(target.mapToGlobal(local)), .25, QPointF())
    QApplication.sendEvent(target, gesture)
    until(lambda: js(web, zoom) == 1.25, "native touchpad zoom")
    assert web.zoomFactor() == 1, "touchpad zoomed the web page instead of the canvas"
    js(web, "ankiBridge.zoomBy(.8, 0, 0)")
    until(lambda: js(web, zoom) == 1, "reset touchpad test zoom")


def text_workflow(mw, board):
    from unittest.mock import patch

    from anki_cali_draw_plus import drawing_clipboard as clip
    from anki_cali_draw_plus.drawing_media import load_clipboard_svg

    original = js(board.web, "ankiBridge.dump()")
    text = "x < y & 中文\nsecond line"
    clipboard = MemoryClipboard()
    try:
        js(board.web, """(() => {
            ankiBridge.load('');
            dispatchEvent(new KeyboardEvent('keydown',{key:'t'}));
            const c=document.getElementById('top');
            c.dispatchEvent(new PointerEvent('pointerdown',{pointerId:740,pointerType:'mouse',
                clientX:210,clientY:180,button:0,buttons:1,bubbles:true}));
        })()""")
        assert js(board.web, "document.activeElement.matches('textarea.ad-text')")
        js(board.web, f"document.activeElement.value={json.dumps(text)}")
        js(board.web, """document.activeElement.dispatchEvent(new KeyboardEvent(
            'keydown',{key:'Enter',ctrlKey:true,bubbles:true}))""")
        stroke = json.loads(js(board.web, "ankiBridge.dump()"))[0]
        assert stroke["t"] == "text" and stroke["s"] == text and stroke["fs"] > 0
        with patch.object(clip, "_clipboard", return_value=clipboard):
            js(board.web, whole("Copy"))
            mime = until(clipboard.mimeData, "copy text with editable SVG")
            svg = bytes(mime.data(clip.DRAWING_MIME))
            assert mime.hasImage() and svg.count(b"<text ") == 2 and b"&lt; y &amp;" in svg
            model = json.loads(load_clipboard_svg(svg)[1])
            assert model[0]["s"] == text
            js(board.web, "ankiBridge.load('')")
            js(board.web, "dispatchEvent(new KeyboardEvent('keydown',{key:'v',ctrlKey:true}))")
            until(lambda: text in (json.loads(js(board.web, "ankiBridge.dump()") or "[]") or [{}])[0].get("s", ""),
                  "editable text pasted into the board")
    finally:
        js(board.web, f"ankiBridge.load({json.dumps(original)});dispatchEvent(new KeyboardEvent('keydown',{{key:'p'}}))")


def filled_rectangle_workflow(board):
    from unittest.mock import patch
    from xml.etree import ElementTree

    from anki_cali_draw_plus import drawing_clipboard as clip
    from anki_cali_draw_plus.drawing_media import load_clipboard_svg

    original = js(board.web, "ankiBridge.dump()")
    clipboard = MemoryClipboard()
    try:
        js(board.web, """(() => {
          ankiBridge.load("");
          dispatchEvent(new KeyboardEvent("keydown", {key:"f"}));
          document.querySelector('[data-cali-tip="Filled rectangle"]').click();
          const top = document.getElementById("top");
          window.drawTest = (type, x, y, buttons) => top.dispatchEvent(new PointerEvent(type, {
            pointerId:726, pointerType:"mouse", button:0, buttons, clientX:x, clientY:y,
          }));
          drawTest("pointerdown", 120, 140, 1);
          drawTest("pointermove", 240, 240, 1);
          drawTest("pointerup", 240, 240, 0);
        })()""")
        stroke = json.loads(js(board.web, "ankiBridge.dump()"))[0]
        assert stroke["t"] == "rect" and stroke["f"] is True
        with patch.object(clip, "_clipboard", return_value=clipboard):
            js(board.web, whole("Copy"))
            mime = until(clipboard.mimeData, "copy filled rectangle as editable SVG")
            svg = bytes(mime.data(clip.DRAWING_MIME))
            assert mime.hasImage() and any(path.get("fill", "").startswith("#")
                                          for path in ElementTree.fromstring(svg).findall(".//{*}path"))
            assert json.loads(load_clipboard_svg(svg)[1])[0]["f"] is True
        js(board.web, """dispatchEvent(new KeyboardEvent("keydown", {key:"e"}));
          drawTest("pointerdown", 180, 190, 1);drawTest("pointerup", 180, 190, 0);""")
        assert not json.loads(js(board.web, "ankiBridge.dump()") or "[]")
    finally:
        js(board.web, f"delete window.drawTest;ankiBridge.load({json.dumps(original)});"
                      "dispatchEvent(new KeyboardEvent('keydown',{key:'p'}))")


def upstream_png_review(mw, addon):
    import importlib
    from types import SimpleNamespace
    from unittest.mock import patch

    from aqt.qt import QBuffer, QIODevice, QImage, QInputDialog, QMenu, QUrl
    from anki_cali_draw_plus import drawing_clipboard as clip
    from anki_cali_draw_plus.drawing_media import drawing_refs, load_png_scene, read_scene, read_png

    col = mw.col
    original_addon = importlib.import_module("1205964508.blackboard")
    image = QImage(160, 80, QImage.Format.Format_ARGB32)
    image.fill(0xFFFFFFFF)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "PNG")
    text = {"t": "text", "c": "#102030", "fs": 16, "p": [[30, 20]], "s": "Upstream\n文字"}
    rectangle = {"t": "rect", "f": True, "c": "#152535", "w": 2, "p": [[32, 48], [90, 75]]}
    payload = original_addon.png_with_scene(
        bytes(buffer.data()), json.dumps({"app": "anki-cali-draw", "v": 1, "els": [text, rectangle]}))
    with_picture = original_addon.png_with_scene(
        bytes(buffer.data()), json.dumps({"app": "anki-cali-draw", "v": 1, "els": [text, {"t": "img"}]}))
    try:
        load_png_scene(with_picture)
    except ValueError as error:
        assert "picture layers" in str(error)
    else:
        raise AssertionError("Plus opened a PNG while dropping its image layers")
    old = col.media.write_data(f"cali-draw-{time.time_ns()}.png", payload)
    deck = col.decks.id("Cali Plus Test")
    note = col.new_note(col.models.by_name("Basic"))
    note["Front"] = f'PNG test <img src="{old}" width="80">'
    note["Back"] = f'Second <img src="{old}" width="75">'
    col.add_note(note, deck)
    mw.col.decks.select(deck)
    mw.moveToState("review")
    reviewer = mw.reviewer
    reviewer.card = note.cards()[0]
    reviewer._showQuestion()
    until(lambda: js(reviewer.web, f'Array.from(document.images).some(i=>i.src.endsWith("{old}")&&i.complete&&i.naturalWidth>0)'),
          "upstream PNG is shown in review")

    menu = QMenu()
    request = SimpleNamespace(mediaUrl=lambda: QUrl(mw.serverURL() + old))
    with patch.object(reviewer.web, "lastContextMenuRequest", return_value=request):
        addon._reviewer_drawing_menu(reviewer.web, menu)
    assert [action.text() for action in menu.actions()] == ["Edit drawing with Plus"]
    with patch.object(QInputDialog, "getItem", side_effect=lambda _p,_t,_l,choices,*_: (choices[0],True)):
        menu.actions()[0].trigger()
        board = until(lambda: addon._editor_board and addon._editor_board.isVisible() and
                      addon._editor_board._target.drawing.filename == old and addon._editor_board, "PNG opened from reviewer")
    assert json.loads(js(board.web, "ankiBridge.dump()"))[0]["s"] == text["s"]
    updated_text = {**text,"s":"Plus 更新 <&"}
    assert json.loads(js(board.web, "ankiBridge.dump()"))[1]["f"] is True
    js(board.web, f"ankiBridge.load({json.dumps(json.dumps([updated_text, rectangle]))})")
    js(board.web, whole("Update drawing"))
    def changed():
        ref = drawing_refs("Front", col.get_note(note.id)["Front"])[0]
        return ref if ref.filename != old else None
    saved = until(changed, "selected reviewer reference updated")
    until(lambda: board._target.drawing.filename == saved.filename, "reviewer PNG save acknowledged")
    assert saved.filename.endswith(".png") and saved.filename.startswith("cali-plus-")
    assert json.loads(read_scene(col, saved.filename)) == [updated_text, rectangle]
    assert json.loads(original_addon.scene_from_png(read_png(col, saved.filename)))["els"] == [updated_text, rectangle]
    previous = saved.filename
    updated_text["s"] += " again"
    js(board.web, f"ankiBridge.load({json.dumps(json.dumps([updated_text, rectangle]))})")
    js(board.web, whole("Update drawing"))
    saved = until(lambda: (ref := changed()) and ref.filename != previous and ref, "second save from the same reviewer drawing")
    until(lambda: board._target.drawing.filename == saved.filename, "second review save acknowledged")
    assert json.loads(read_scene(col, saved.filename)) == [updated_text, rectangle]
    until(lambda: js(reviewer.web, f'Array.from(document.images).some(i=>i.src.endsWith("{saved.filename}"))'),
          "updated PNG appeared in the reviewer")
    current = col.get_note(note.id)
    assert 'width="80"' in current["Front"] and old in current["Back"]
    board.hide_panel()

    browser = real_editor(col, current)
    try:
        menu = QMenu()
        request = SimpleNamespace(mediaUrl=lambda: QUrl(mw.serverURL() + saved.filename))
        with patch.object(browser.editor.web, "lastContextMenuRequest", return_value=request):
            addon._editor_drawing_menu(browser.editor.web, menu)
        assert [action.text() for action in menu.actions()] == ["Edit drawing with Plus", "Copy editable drawing"]
        clipboard = MemoryClipboard()
        with patch.object(clip, "_clipboard", return_value=clipboard):
            menu.actions()[1].trigger()
            mime = until(clipboard.mimeData, "PNG edit metadata copied")
            assert mime.hasImage() and mime.hasFormat(clip.DRAWING_PNG_MIME)
    finally:
        browser.close()
    return saved.filename


def review_tools(mw, addon, note):
    from unittest.mock import patch

    from anki_cali_draw_plus import drawing_clipboard as clip

    mw.col.decks.select(note.cards()[0].did)
    mw.moveToState("review")
    until(lambda: mw.reviewer.card, "reviewer launched")
    addon.toggle_annotation()
    web = mw.reviewer.web
    until(lambda: js(web, "!!window.__caliplus"), "review annotation loaded")
    result = js(web, """(() => {
      const before=__caliplus.dump();
      const root=[...document.querySelectorAll('div')].map(e=>e.shadowRoot).find(r=>r&&r.querySelector('.ad-wl'));
      if(!root || root.querySelector('.ad-wl').textContent!=='2')return false;
      const canvas=root.getElementById('top');
      const pen={pointerId:101,pointerType:'pen',button:0,clientX:100,clientY:100};
      canvas.dispatchEvent(new PointerEvent('pointerdown',pen));
      canvas.dispatchEvent(new PointerEvent('pointerup',pen));
      const width=JSON.parse(__caliplus.dump()).at(-1).w;
      __caliplus.setTheme(true);
      __caliplus.load('[{"t":"pen","hl":true,"c":"auto","w":15,"p":[[5,6],[9,10]]}]');
      const stroke=JSON.parse(__caliplus.dump())[0];
      __caliplus.setTheme(false);
      __caliplus.load(before);
      return width===2 && stroke.hl && stroke.w===15;
    })()""")
    assert result, "annotation highlighter or theme change failed"
    clipboard = MemoryClipboard()
    with patch.object(clip, "_clipboard", return_value=clipboard):
        overlay_click = """[...document.querySelectorAll('div')].map(e=>e.shadowRoot)
            .find(r=>r&&r.getElementById('bar')).querySelector('[data-tip="TIP"]').click()"""
        js(web, """__caliplus.load('[{"t":"pen","hl":true,"c":"auto","w":15,"p":[[5,6],[9,10]]}]')""")
        js(web, overlay_click.replace("TIP", "Copy editable drawing"))
        assert until(clipboard.mimeData, "annotation copies editable ink").hasImage()
        js(web, "__caliplus.load('')")
        js(web, overlay_click.replace("TIP", "Paste editable strokes"))
        until(lambda: len(json.loads(js(web, "__caliplus.dump()") or "[]")) == 1, "annotation pastes editable ink")
    addon.toggle_annotation()
    addon.toggle_board()
    board = until(lambda: addon._board and addon._board._ready and addon._board, "review blackboard ready")
    assert js(board.web, "ankiBridge.dump()") == "", "editor ink leaked into review blackboard"
    assert js(board.web, "document.querySelector('.ad-wl').textContent") == "2"
    js(board.web, "ankiBridge.load('[{\"t\":\"pen\",\"c\":\"auto\",\"w\":3,\"p\":[[25,30]]}]')")
    with patch.object(clip, "_clipboard", return_value=clipboard):
        clipboard.data = None
        js(board.web, whole("Copy"))
        mime = until(clipboard.mimeData, "review blackboard clipboard image")
        assert mime.hasImage() and mime.hasFormat(clip.DRAWING_MIME)
    native_wheel_zoom(board)
    text_workflow(mw, board)
    filled_rectangle_workflow(board)
    board.web.eval((ROOT / "tests/erase_navigation.js").read_text())
    erase = until(lambda: js(board.web, "window.eraseNavigationCheck || null"), "large drawing erase")
    assert "error" not in erase, erase
    print("Erase navigation", json.dumps(erase))
    board.web.eval((ROOT / "tests/marquee_navigation.js").read_text())
    marquee = until(lambda: js(board.web, "window.marqueeNavigationCheck || null"), "marquee edge and wheel navigation")
    assert marquee == "ok", marquee
    board.web.eval((ROOT / "tests/zoom_navigation.js").read_text())
    zoom = until(lambda: js(board.web, "window.zoomNavigationCheck || null"), "sustained zoom and repaint at rest")
    assert "error" not in zoom, zoom
    print("Zoom navigation", json.dumps(zoom))
    board.web.eval((ROOT / "tests/gpu_navigation.js").read_text())
    navigation = until(lambda: js(board.web, "window.gpuNavigationCheck || null"), "cached canvas navigation")
    assert "error" not in navigation, navigation
    print("Canvas navigation", json.dumps(navigation))
    performance_report(board)
    addon.toggle_board()


def performance_report(board):
    from unittest.mock import patch

    from aqt.qt import QApplication, QPushButton, QTabWidget
    from anki_cali_draw_plus import performance
    from anki_cali_draw_plus.settings import SettingsDialog

    export = TEST / "performance-report.json"
    export.unlink(missing_ok=True)
    result = []

    def click_record():
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, SettingsDialog)
        dialog.findChild(QTabWidget).setCurrentIndex(1)
        button = next(button for button in dialog.findChildren(QPushButton)
                      if button.text() == "Record blackboard performance…")
        result.append(True)
        button.click()

    with patch.object(performance, "RECORD_MS", 1800), \
         patch.object(performance, "askUser", return_value=True), \
         patch.object(performance.QFileDialog, "getSaveFileName", return_value=(str(export), "JSON")):
        QTimer.singleShot(150, click_record)
        board.bar.settings_button.click()
        assert result == [True]
        until(lambda: js(board.web, "!!CaliPlusPerformance.active"), "performance recording armed")
        board.web.eval("""(async () => {
          const canvas = document.getElementById("top");
          const frame = () => new Promise(requestAnimationFrame);
          const send = (type, clientY) => canvas.dispatchEvent(new PointerEvent(type, {
            pointerType: "touch", pointerId: 808, clientX: 170, clientY, buttons: 1,
          }));
          send("pointerdown", 200);
          for (let i = 0; i < 12; i++) { send("pointermove", 200 + i*13); await frame(); }
          send("pointerup", 343);
          for (let i = 0; i < 12; i++) {
            canvas.dispatchEvent(new WheelEvent("wheel", {deltaY: 14, cancelable: true}));
            await frame();
          }
        })()""")
        until(export.is_file, "performance report saved")

    report = json.loads(export.read_bytes())
    assert report["schemaVersion"] == 1 and report["qtGui"]["guiTimerIntervalsMs"]
    assert report["environment"]["anki"] and report["environment"]["processArchitecture"]
    web = report["webEngine"]
    assert web["initial"]["renderer"] and web["initial"]["cssViewport"][0] > 0
    for gesture in ("wheel", "touch"):
        metrics = web["metrics"][gesture]
        assert metrics["inputSamples"] == 12 and metrics["frameMs"]["count"] > 0, metrics
        assert metrics["viewWorkMs"]["count"] > 0, metrics
    assert not js(board.web, "!!CaliPlusPerformance.active")
    print("Performance report recorded wheel and touch timings")


def editor_window_controls(board, editor):
    from anki import lang
    from aqt.qt import QApplication, QDialogButtonBox, QTabWidget, Qt, QWebEngineSettings
    from anki_cali_draw_plus.i18n import interface_language
    from anki_cali_draw_plus.settings import SettingsDialog

    board.resize(850, 710)
    normal_size = board.size()
    board.bar.maximize_button.click()
    until(board.isMaximized, "canvas maximized from its title bar")
    assert board.bar.maximize_button.accessibleName() == "Restore"
    assert board.size().width() >= normal_size.width()
    original = js(board.web, "ankiBridge.dump()")

    def change_language(value, tab, paper=None, acceleration=None):
        result = []

        def inspect_and_save():
            dialog = QApplication.activeModalWidget()
            try:
                assert isinstance(dialog, SettingsDialog), "settings did not become the active modal window"
                assert dialog.parentWidget() is board
                assert dialog.windowHandle().transientParent() is board.windowHandle()
                assert dialog.windowModality() == Qt.WindowModality.WindowModal
                if sys.platform == "win32":
                    import win32gui
                    hwnd = int(dialog.winId())
                    canvas_hwnd = int(board.winId())
                    while hwnd and hwnd != canvas_hwnd:
                        hwnd = win32gui.GetWindow(hwnd, 2)  # GW_HWNDNEXT, next lower in the native Z order
                    assert hwnd == canvas_hwnd, "native settings window is behind the canvas"
                assert dialog.findChild(QTabWidget).tabText(0) == tab
                dialog.language.setCurrentIndex(dialog.language.findData(value))
                if paper is not None:
                    dialog.paper.setCurrentIndex(dialog.paper.findData(paper))
                if acceleration is not None:
                    dialog.acceleration.setChecked(acceleration)
                dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Save).click()
                result.append(True)
            except Exception:
                result.append(traceback.format_exc())
                if isinstance(dialog, SettingsDialog):
                    dialog.reject()

        QTimer.singleShot(120, inspect_and_save)
        board.bar.settings_button.click()
        assert result == [True], result
        assert board.isMaximized(), "settings save should leave the canvas maximized"

    canvas_acceleration = QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled
    assert board.web.settings().testAttribute(canvas_acceleration)
    change_language("zh_CN", "General", paper="ruled", acceleration=False)
    assert board.bar.maximize_button.toolTip() == "还原"
    assert js(board.web, "document.querySelector('[data-cali-tip=Pen]').getAttribute('data-tip')") == "画笔"
    until(lambda: js(board.web, "document.body.classList.contains('ruled')"), "ruling applied from Settings")
    assert aqt.mw.addonManager.getConfig("anki_cali_draw_plus")["board_paper"] == "ruled"
    assert not board.web.settings().testAttribute(canvas_acceleration)
    until(lambda: js(board.web, "document.getElementById('base').dataset.renderer === 'canvas2d'"), "hardware acceleration turned off")
    paper_styles = """() => {
      const style = getComputedStyle(document.getElementById('paper-rules'));
      return [new DOMMatrix(style.transform).f, style.backgroundSize];
    }"""
    offset, spacing = js(board.web, f"({paper_styles})()")
    moved, new_spacing = js(board.web, f"ankiBridge.nudge(7);({paper_styles})()")
    assert moved != offset and new_spacing == spacing, "panning moves ruling without repainting its pattern"
    restored = js(board.web, f"ankiBridge.nudge(-7);({paper_styles})()")
    assert abs(restored[0] - offset) < .001 and restored[1] == spacing
    change_language("en", "常规", acceleration=True)
    assert board.web.settings().testAttribute(canvas_acceleration)
    until(lambda: js(board.web, "document.getElementById('base').dataset.renderer !== 'canvas2d'"), "hardware acceleration turned on")
    assert board.bar.maximize_button.toolTip() == "Restore"
    change_language("auto", "General", paper="plain")
    until(lambda: js(board.web, "!document.body.classList.contains('ruled')"), "plain paper restored")
    actual = lang.current_lang
    try:
        lang.current_lang = "zh-CN"
        assert interface_language() == "zh_CN"
        lang.current_lang = "en_US"
        assert interface_language() == "en"
    finally:
        lang.current_lang = actual

    board.bar.minimize_button.click()
    until(board.isMinimized, "canvas minimized from the title bar")
    session = board._session
    js(editor.web, "document.getElementById('caliplus_editor').click()")
    until(lambda: board.isVisible() and not board.isMinimized(), "editor button restores minimized canvas")
    assert board.isMaximized() and board._session == session, "restore should keep the editor session and window mode"
    board.bar.maximize_button.click()
    until(lambda: not board.isMaximized(), "canvas restored to normal size")
    assert board.size() == normal_size
    assert js(board.web, "ankiBridge.dump()") == original
    frame_cursor_and_snap(board)


def frame_cursor_and_snap(board):
    from unittest.mock import patch

    from aqt.qt import (QApplication, QEvent, QGuiApplication, QInputDevice, QMouseEvent, QPoint, QPointF,
                        QPointingDevice, Qt)
    from anki_cali_draw_plus import blackboard

    def mouse(widget, kind, point, *, buttons=Qt.MouseButton.LeftButton, device=None):
        button = Qt.MouseButton.NoButton if kind == QEvent.Type.MouseMove else Qt.MouseButton.LeftButton
        point = QPointF(point)
        event = QMouseEvent(kind, widget.mapFromGlobal(point), point,
                            button, buttons, Qt.KeyboardModifier.NoModifier,
                            device or QPointingDevice.primaryPointingDevice())
        QApplication.sendEvent(widget, event)

    strip = next(item for item in board.findChildren(blackboard.ResizeStrip) if item.y() == 0)
    corner = strip.mapToGlobal(QPoint(1, 1))
    mouse(strip, QEvent.Type.MouseMove, corner, buttons=Qt.MouseButton.NoButton)
    assert strip.cursor().shape() == Qt.CursorShape.SizeFDiagCursor
    assert board.cursor().shape() == Qt.CursorShape.ArrowCursor
    assert board.web.cursor().shape() != Qt.CursorShape.SizeFDiagCursor
    pen = QPointingDevice("Synthetic pen", 253, QInputDevice.DeviceType.Stylus,
                          QPointingDevice.PointerType.Pen, QInputDevice.Capability.Pressure, 1, 1)
    mouse(strip, QEvent.Type.MouseMove, corner, buttons=Qt.MouseButton.NoButton, device=pen)
    assert strip.cursor().shape() == Qt.CursorShape.ArrowCursor

    if sys.platform != "win32":
        return
    from ctypes.wintypes import POINT

    import win32con
    import win32gui
    from anki_cali_draw_plus import windows_snap

    with patch.object(blackboard, "_mouse_message_info", return_value=0xFF515782):
        mouse(strip, QEvent.Type.MouseMove, corner, buttons=Qt.MouseButton.NoButton)
        assert strip.cursor().shape() == Qt.CursorShape.ArrowCursor
    normal = board.geometry()
    scene = js(board.web, "ankiBridge.dump()")
    screen = board.screen()
    logical = screen.geometry()
    ratio = screen.devicePixelRatio()
    hwnd = int(board.winId())
    info = windows_snap.monitor_info(POINT(*win32gui.ClientToScreen(hwnd, (20, 20))))
    assert info is not None
    monitor, work = info.monitor, info.work
    middle = (work.left + work.right) // 2
    y = (work.top + work.bottom) // 2
    zones = (
        (POINT(monitor.left, y), (work.left, work.top, middle, work.bottom)),
        (POINT(monitor.right - 1, y), (middle, work.top, work.right, work.bottom)),
        (POINT(middle, y), None),
    )
    bar = board.bar

    def post_mouse(message, x, y, keys=win32con.MK_LBUTTON):
        packed = (x & 0xffff) | ((y & 0xffff) << 16)
        win32gui.PostMessage(hwnd, message, keys, packed)

    try:
        board.resize(500, normal.height())
        until(lambda: js(board.web, """
          innerWidth <= 500 && document.getElementById('zoombar').getBoundingClientRect().bottom
            < document.getElementById('acts').getBoundingClientRect().top
        """), "zoom and drawing actions are accessible in a narrow window")
        board.setGeometry(normal)
        for native, expected in zones:
            point = QPointF(logical.x() + (native.x - monitor.left) / ratio,
                            logical.y() + (native.y - monitor.top) / ratio)
            if native.x == monitor.right - 1 and ratio == 2 and (monitor.right - monitor.left) % 2 == 0:
                assert QApplication.screenAt(point.toPoint()) is not screen, "the old rounding failure must be exercised"
            with patch.object(windows_snap, "_cursor_position", return_value=native):
                post_mouse(win32con.WM_LBUTTONDOWN, round((bar.x() + 140) * ratio), round((bar.y() + 12) * ratio))
                until(lambda: bar._press is not None, "Windows dispatched the title-bar press")
                post_mouse(win32con.WM_MOUSEMOVE, *win32gui.ScreenToClient(hwnd, (native.x, native.y)))
                until(lambda: bar._drag_offset is not None, "Windows dispatched the title-bar move")
                if expected is not None:
                    assert bar._preview.isVisible()
                    preview_bounds = win32gui.GetWindowRect(int(bar._preview.winId()))
                    assert preview_bounds == expected, (preview_bounds, expected)
                post_mouse(win32con.WM_LBUTTONUP, *win32gui.ScreenToClient(hwnd, (native.x, native.y)), keys=0)
                until(lambda: bar._press is None, "Windows dispatched the title-bar release")
            assert not bar._preview.isVisible()
            if expected is not None:
                assert win32gui.GetWindowRect(hwnd) == expected and bar.is_snapped()
                assert win32gui.ClientToScreen(hwnd, (0, 0)) == expected[:2]
                assert win32gui.ClientToScreen(hwnd, win32gui.GetClientRect(hwnd)[2:]) == expected[2:]
                assert all(strip.isHidden() for strip in board._resize_strips)
                board.layout().activate()
                assert board.web.x() == 0 and board.web.width() == board.width()
                assert board.web.geometry().bottom() == board.rect().bottom()
            else:
                assert board.size() == normal.size() and not bar.is_snapped()
                assert all(strip.isVisible() for strip in board._resize_strips)

        board.move(screen.availableGeometry().center() - QPoint(200, 100))
        start = board.pos()
        origin = bar.mapToGlobal(QPoint(140, 12))
        threshold = QGuiApplication.styleHints().startDragDistance()
        with patch.object(board, "move", wraps=board.move) as move, \
             patch.object(windows_snap, "current_target", return_value=None):
            mouse(bar, QEvent.Type.MouseButtonPress, origin)
            for dx in range(threshold + 1, threshold + 41):
                mouse(bar, QEvent.Type.MouseMove, origin + QPoint(dx, 0))
            assert move.call_count == 1, "only the first sample moves the window immediately"
            until(lambda: board.pos() == start + QPoint(threshold + 40, 0), "window follows the latest sample")
            assert move.call_count == 2
            until(lambda: not bar._move_timer.isActive(), "window catches up to the pointer")
            mouse(bar, QEvent.Type.MouseMove, origin + QPoint(threshold + 43, 0))
            mouse(bar, QEvent.Type.MouseMove, origin + QPoint(threshold + 45, 0))
            assert move.call_count == 3
            mouse(bar, QEvent.Type.MouseButtonRelease, origin + QPoint(threshold + 48, 0),
                  buttons=Qt.MouseButton.NoButton)
            assert board.pos() == start + QPoint(threshold + 48, 0), "release uses the final pointer position"
            pause(40)
            assert move.call_count == 4, "no stale movement after release"

        assert js(board.web, "ankiBridge.dump()") == scene
    finally:
        bar._end_drag()
        bar.clear_snap()
        board.setGeometry(normal)


def add_mode(mw, addon):
    from anki_cali_draw_plus.drawing_media import drawing_refs

    addons = mw.addonManager
    cfg = addons.getConfig("anki_cali_draw_plus")
    assert addons.addonConfigDefaults("anki_cali_draw_plus")["placement"] == "right_half"
    addons.writeConfig("anki_cali_draw_plus", {**cfg, "placement": "beside"})
    dialog = aqt.dialogs.open("AddCards", mw)
    editor = dialog.editor
    area = dialog.screen().availableGeometry()
    width = min(650, area.width() // 2)
    dialog.setGeometry(area.right() - width - 30, area.top() + 65, width, min(550, area.height() - 100))
    front = f"Cali Plus Add workflow {time.time_ns()}"
    editor.note["Front"] = front
    editor.loadNote(focusTo=1)
    until(lambda: js(editor.web, "!!document.getElementById('caliplus_editor')"), "Add toolbar ready")
    editor.currentField = 1
    main_state = mw.windowState()
    mw.showMinimized()
    try:
        js(editor.web, "document.getElementById('caliplus_editor').click()")
        board = until(lambda: addon._editor_board._target.editor is editor and addon._editor_board.isVisible() and addon._editor_board,
                      "Add mode opens a separate drawing even when the main window is minimized")
        assert dialog.isVisible() and not dialog.isMinimized() and mw.isMinimized()
        assert board.windowHandle().transientParent() is dialog.windowHandle()
        if sys.platform == "win32":
            import win32gui
            assert win32gui.GetWindow(int(board.winId()), 4) == int(dialog.winId())  # GW_OWNER
            assert win32gui.IsWindowVisible(int(dialog.winId())) and not win32gui.IsIconic(int(dialog.winId()))
        if dialog.frameGeometry().left() - area.left() >= 350:
            assert not board.frameGeometry().intersects(dialog.frameGeometry())
    finally:
        mw.setWindowState(main_state)
    js(board.web, "ankiBridge.load('[{\"t\":\"pen\",\"c\":\"auto\",\"w\":3,\"p\":[[25,30]]}]')")
    editor_window_controls(board, editor)
    cfg = addons.getConfig("anki_cali_draw_plus")
    addons.writeConfig("anki_cali_draw_plus", {**cfg, "placement": "right_half"})
    board.apply_config()
    board.hide_panel()
    board.show_panel()
    if sys.platform == "win32":
        from anki_cali_draw_plus import windows_snap
        bounds = windows_snap.right_half(int(dialog.winId()))
        assert bounds and windows_snap.window_bounds(int(board.winId())) == bounds
        assert board.bar.is_snapped() and not any(strip.isVisible() for strip in board._resize_strips)
    addons.writeConfig("anki_cali_draw_plus", cfg)
    board.apply_config()
    board.hide_panel()
    dialog.move(area.left() + 30, dialog.y())
    editor.currentField = 1
    js(editor.web, "document.getElementById('caliplus_editor').click()")
    until(board.isVisible, "canvas reopens beside the moved editor")
    assert dialog.isVisible() and not dialog.isMinimized()
    if area.right() - dialog.frameGeometry().right() >= 350:
        assert board.frameGeometry().left() > dialog.frameGeometry().right()
    clipboard_roundtrip(mw, board, editor)
    js(board.web, whole("Insert into note"))
    ref = until(lambda: drawing_refs("Back", editor.note["Back"]), "image inserted in Add mode")[0]
    assert "max-height: none" in editor.note["Back"]
    until(lambda: editor_image(editor.web, ref.filename), "Add editor image")
    dialog.addCards()
    until(lambda: any(ref.filename in mw.col.get_note(nid)["Back"]
                      for nid in mw.col.find_notes(f'"{front}"')), "Add saved the note")
    board.hide_panel()
    dialog.close()


def github_update(mw, addon):
    from unittest.mock import MagicMock, patch

    from anki_cali_draw_plus import updater

    response = MagicMock()
    response.__enter__.return_value = response
    response.geturl.return_value = updater.RELEASES
    response.read.return_value = b"example"
    response.headers = {"Content-Length": "7"}
    with patch.object(updater, "urlopen", side_effect=[ConnectionResetError(), response]) as request:
        assert updater._download(updater.RELEASES, 10, {"github.com"}, "text/plain") == b"example"
        assert request.call_count == 2

    manifest = target / "manifest.json"
    current = json.loads(manifest.read_bytes())
    # Exercise the menu with an artificially older version in the isolated copy.
    manifest.write_text(json.dumps({**current, "human_version": "0.2.8"}))
    manager = mw.addonManager
    saved = {**manager.getConfig("anki_cali_draw_plus"), "cursor_size": 31}
    manager.writeConfig("anki_cali_draw_plus", saved)
    original_meta = manager.addonMeta("1205964508")
    user_file = target / "user_files" / "test-update-data.txt"
    user_file.parent.mkdir(exist_ok=True)
    user_file.write_text("retain me")
    menu = next(action.menu() for action in mw.form.menuTools.actions() if action.text() == addon.NAME)
    action = next(action for action in menu.actions() if "GitHub" in action.text())
    messages = []
    ask, info, warning, open_link = updater.askUser, updater.showInfo, updater.showWarning, updater.openLink
    api_descriptor = updater._api_release_descriptor

    def reject_api():
        raise AssertionError("The published update should work without the GitHub REST API")

    def approve(message, **kwargs):
        if message.startswith("Install Anki-Cali Draw Plus "):
            return True
        messages.append(message)
        return False

    updater.askUser = approve
    updater.showInfo = updater.showWarning = lambda message, **kwargs: messages.append(message)
    updater.openLink = lambda url: messages.append(url)
    updater._api_release_descriptor = reject_api
    try:
        action.trigger()
        until(lambda: messages, "GitHub update menu completed", seconds=50)
        assert "was installed" in messages[0], messages
        assert manager.getConfig("anki_cali_draw_plus") == saved
        assert user_file.read_text() == "retain me"
        assert manager.addonMeta("1205964508") == original_meta and manager.isEnabled("1205964508")
        version = json.loads(manifest.read_bytes())["human_version"]
        assert version == current["human_version"]
        assert updater.find_update(version) is None
    finally:
        updater.askUser, updater.showInfo, updater.showWarning, updater.openLink = ask, info, warning, open_link
        updater._api_release_descriptor = api_descriptor


def tall_drawing_in_preview_and_review(mw):
    from aqt.qt import QBuffer, QImage, QIODevice
    from anki_cali_draw_plus.blackboard import save_config
    from anki_cali_draw_plus.drawing_media import DEFAULT_IMAGE_HTML, media_name

    col = mw.col
    svg = (b'<svg xmlns="http://www.w3.org/2000/svg" width="657" height="2420" viewBox="0 0 657 2420">'
           b'<path stroke="black" d="M10 10 L650 2400"/></svg>')
    filename = col.media.write_data(media_name(svg), svg)
    image = QImage(1080, 2400, QImage.Format.Format_RGB32)
    image.fill(0xFF445566)
    data = QBuffer()
    data.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(data, "PNG")
    raster = col.media.write_data("cali-test-raster.png", bytes(data.data()))
    styled = save_config()["image_html"].format(filename=filename, width=657)
    assert styled == DEFAULT_IMAGE_HTML.format(filename=filename, width=657)
    deck = col.decks.id(f"Cali Plus tall drawing test {time.time_ns()}")
    note = col.new_note(col.models.by_name("Basic"))
    note["Front"] = (
        f'<img id="legacy" src="{filename}" width="657"><br>'
        f'{styled.replace("<img ", "<img id=portable ", 1)}<br>'
        f'<img id="raster" src="{raster}">'
    )
    note["Back"] = "Tall drawing test"
    col.add_note(note, deck)

    measure = """(() => {
      const read=id=>{
        const img=document.getElementById(id);
        if(!img?.naturalWidth)return null;
        const b=img.getBoundingClientRect();
        return [b.width,b.height,getComputedStyle(img).maxHeight];
      };
      const sizes=['legacy','portable','raster'].map(read);
      return sizes.every(Boolean) && [document.getElementById('qa').clientWidth,...sizes];
    })()"""

    def verify(web):
        available, legacy, portable, control = until(lambda: js(web, measure), "all tall test images loaded")
        for width, height, max_height in (legacy, portable):
            assert max_height == "none"
            assert abs(width - min(657, available)) <= 1, (width, available)
            assert abs(height - width * 2420 / 657) <= 1, (width, height)
        assert control[2] != "none" and control[1] < legacy[1]
        return legacy[0]

    browser = real_editor(col, note)
    try:
        browser.onTogglePreview()
        preview = until(lambda: browser._previewer and browser._previewer._web and browser._previewer, "browser preview shown")
        preview.resize(820, 575)
        normal = verify(preview._web)
        preview.resize(400, 575)
        until(lambda: verify(preview._web) < normal, "tall drawing fits a narrow preview")
        js(preview._web, 'document.getElementById("cali-plus-card-images").remove()')
        _, legacy, portable, _ = js(preview._web, measure)
        assert legacy[2] != "none" and portable[2] == "none"
    finally:
        browser.close()

    assert mw.state == "review"
    reviewer = mw.reviewer
    reviewer.card = note.cards()[0]
    reviewer._showQuestion()
    verify(reviewer.web)
    reviewer._showAnswer()
    until(lambda: js(reviewer.web, "document.getElementById('qa').innerText.includes('Tall drawing test')"), "answer rendered")
    verify(reviewer.web)


def media_cleanup(mw, note):
    from types import SimpleNamespace
    from unittest.mock import patch

    from anki_cali_draw_plus.drawing_media import media_name
    from anki_cali_draw_plus.media_cleanup import cleanup_previous_session, find_unused, queue_media_check, trash_unused

    col = mw.col
    folder = Path(col.media.dir())

    def asset(label):
        content = f'<svg xmlns="http://www.w3.org/2000/svg"><desc>{label}-{time.time_ns()}</desc></svg>'.encode()
        return col.media.write_data(media_name(content), content)

    obsolete, callback, in_template, in_note_link = (asset(label) for label in ("old", "queued", "template", "link"))
    foreign = col.media.write_data("not-from-plus.svg", b'<svg xmlns="http://www.w3.org/2000/svg"/>')
    notetype = col.models.get(note.mid)
    css = notetype["css"]
    notetype["css"] += f'\n.card {{ background-image: url("{in_template}"); }}'
    col.models.update_dict(notetype)
    back = note["Back"]
    note["Back"] += f'<a href="{in_note_link}">drawing reference</a>'
    col.update_note(note)
    try:
        sample = {obsolete, callback, in_template, in_note_link, foreign}
        with patch.object(col.media, "check", side_effect=AssertionError("unneeded full media scan")):
            assert not find_unused(col, {in_template, in_note_link, foreign})
        assert find_unused(col, sample) == {obsolete, callback}
        assert trash_unused(col, sample - {callback}) == 1
        assert not (folder / obsolete).exists() and all((folder / name).exists() for name in sample - {obsolete})
        col.media.restore_trash()
        assert (folder / obsolete).exists()
        note["Back"] += "<!-- unsynced edit -->"
        col.update_note(note)
        assert col.undo_status().undo
        queue_media_check(callback, in_template, in_note_link)
        cleanup_previous_session()
        pause(3300)
        assert col.undo_status().undo and (folder / callback).exists() and (folder / obsolete).exists()
        # This test is running mid-session. Simulate the empty history of
        # a fresh offline profile to exercise its scheduled startup sweep.
        with patch.object(col, "undo_status", return_value=SimpleNamespace(undo="", redo="")):
            cleanup_previous_session()
            until(lambda: not (folder / callback).exists() and not (folder / obsolete).exists(),
                  "offline cleanup includes both queued and older unused drawings")
        assert (folder / in_template).exists() and (folder / in_note_link).exists()
        assert (folder / foreign).exists(), "cleanup touched another add-on's SVG"
    finally:
        note["Back"] = back
        col.update_note(note)
        notetype["css"] = css
        col.models.update_dict(notetype)


def media_cleanup_sync(mw, nid, endpoint):
    from unittest.mock import patch
    from urllib.parse import urlsplit

    from aqt.sync import full_upload
    from aqt.qt import QBuffer, QImage, QIODevice
    from aqt.utils import tr
    from anki_cali_draw_plus.drawing_media import media_name

    assert urlsplit(endpoint).hostname == "127.0.0.1", "Use an isolated local sync server"
    completions = []
    errors = []

    def record_sync_error(_mw, error):
        errors.append(error)

    def media_progress(progress):
        if progress == tr.sync_media_complete():
            completions.append(progress)

    def sync(start, transfers=1):
        before = len(completions)
        start()
        until(lambda: errors or (len(completions) >= before + transfers and not mw.media_syncer.is_syncing()),
              "local sync and media transfers", seconds=30)
        assert not errors, errors

    auth = mw.col.sync_login("cali-sync-test", "fixture-password", endpoint)
    mw.pm.set_custom_sync_url(endpoint)
    mw.pm.set_sync_key(auth.hkey)
    aqt.gui_hooks.media_sync_did_progress.append(media_progress)
    try:
        with patch("aqt.sync.handle_sync_error", record_sync_error):
            initial_sync = mw.col.sync_collection(mw.pm.sync_auth(), sync_media=False)
            sync(lambda: full_upload(mw, initial_sync.server_media_usn, lambda: None))
        col = mw.col
        folder = Path(col.media.dir())
        old = f'<svg xmlns="http://www.w3.org/2000/svg"><desc>{time.time_ns()}</desc></svg>'.encode()
        filename = col.media.write_data(media_name(old), old)
        image = QImage(2, 2, QImage.Format.Format_ARGB32)
        image.fill(0xff00ff00)
        image_file = QBuffer()
        image_file.open(QIODevice.OpenModeFlag.WriteOnly)
        assert image.save(image_file, "PNG")
        old_png = bytes(image_file.data())
        png_name = col.media.write_data(media_name(old_png), old_png)
        foreign = col.media.write_data(f"cali-draw-{time.time_ns()}.png", old_png)
        note = col.get_note(nid)
        back = note["Back"]
        note["Back"] = back + f'<img src="{filename}"><img src="{png_name}">'
        col.update_note(note)
        with patch("aqt.sync.handle_sync_error", record_sync_error):
            sync(mw.onSync)
        note["Back"] = back
        col.update_note(note)
        assert filename not in mw.pm.profile.get("caliPlusObsoleteDrawings", [])
        assert png_name not in mw.pm.profile.get("caliPlusObsoleteDrawings", [])
        sync(mw.media_syncer.start)
        pause(950)
        assert col.undo_status().undo, "media-only sync did not retain collection undo history"
        assert all((folder / name).exists() for name in (filename, png_name)), "media-only sync broke Undo"
        with patch("aqt.sync.handle_sync_error", record_sync_error):
            sync(mw.onSync, transfers=2)
        assert all(not (folder / name).exists() for name in (filename, png_name)), "sync did not clean unqueued drawings"
        assert (folder / foreign).exists()
        assert not col.media.check().missing
        col.media.restore_trash()
        assert (folder / filename).read_bytes() == old
        assert (folder / png_name).read_bytes() == old_png
        print("Sync cleanup: media-only kept Undo, normal sync sent PNG and SVG deletions, trash restored original bytes")
    finally:
        aqt.gui_hooks.media_sync_did_progress.remove(media_progress)
        mw.pm.clear_sync_auth()
        mw.pm.set_custom_sync_url(None)


def run():
    browser = preview = None
    try:
        mw = aqt.mw
        col = until(lambda: mw.col, "isolated Anki collection")
        import anki_cali_draw_plus as add_on
        from anki_cali_draw_plus.drawing_media import drawing_refs, read_scene

        assert "1205964508" in sys.modules, "upstream did not load alongside Plus"
        toolbar = mw.toolbar.web
        ready = "document.querySelectorAll('#caliplus_board svg, #caliplus_annotate svg').length===2"
        until(lambda: js(toolbar, ready), "Plus toolbar icon rendering")
        original_visibility = "['ankicali_board','ankicali_annotate'].map(id=>getComputedStyle(document.getElementById(id)).display)"
        assert js(toolbar, original_visibility) == ["none", "none"]
        pm = mw.addonManager
        config = pm.getConfig("anki_cali_draw_plus")
        original = pm.addonMeta("1205964508")
        pm.writeConfig("anki_cali_draw_plus", {**config, "hide_upstream_buttons": False})
        mw.toolbar.draw()
        until(lambda: js(toolbar, ready), "toolbar refresh without deduplication")
        assert all(style != "none" for style in js(toolbar, original_visibility))
        pm.writeConfig("anki_cali_draw_plus", config)
        mw.toolbar.draw()
        assert pm.addonMeta("1205964508") == original and pm.isEnabled("1205964508")
        fixture = TEST / "fixture.json"
        if STAGE == "write":
            cfg = pm.getConfig("anki_cali_draw_plus")
            pm.writeConfig("anki_cali_draw_plus", {k: v for k, v in cfg.items() if k != "pen_width"})
            deck = col.decks.id("Cali Plus Test")
            model = col.models.by_name("Basic")
            note = col.new_note(model)
            note["Front"] = "Cali Plus SVG test"
            note["Back"] = "Preserve <b>this text</b>."
            col.add_note(note, deck)
            browser = real_editor(col, note)
            browser.editor.currentField = 1
            js(browser.editor.web, "document.getElementById('caliplus_editor').click()")
            board = until(lambda: add_on._editor_board and add_on._editor_board._ready and add_on._editor_board,
                          "Plus editor toolbar opens the board")
            result = js(board.web, (ROOT / "tests/input.js").read_text())
            assert result == "ok", result
            pause(220)
            result = js(board.web, (ROOT / "tests/touch.js").read_text())
            assert result == "ok", result
            saved = until(lambda: drawing_refs("Back", col.get_note(note.id)["Back"]), "initial SVG save")[0]
            until(lambda: board._target.drawing is not None, "save acknowledgement")
            assert not js(board.web, "ankiBridge.isDirty()"), "acknowledged save should reset the baseline"
            until(lambda: saved.filename in browser.editor.note["Back"] and editor_image(browser.editor.web, saved.filename),
                  "inserted image appears in the live editor")
            strokes = json.loads(read_scene(col, saved.filename))
            assert len(strokes) == 5 and abs(strokes[0]["p"][1][3] - .8) < .01, strokes
            assert col.get_note(note.id)["Back"].startswith("Preserve <b>this text</b>.")
            assert js(board.web, "document.querySelector('.ad-wl').textContent") == "3"
            js(board.web, """(() => {
              const slider=document.querySelector('.ad-slider.v'), rect=slider.getBoundingClientRect();
              const p={pointerId:111,pointerType:'pen',button:0,clientX:rect.left+2,clientY:rect.bottom-rect.height/39};
              slider.dispatchEvent(new PointerEvent('pointerdown',p));
              slider.dispatchEvent(new PointerEvent('pointerup',p));
            })()""")
            until(lambda: pm.getConfig("anki_cali_draw_plus")["pen_width"] == 2, "slider stores width 2")
            # Close the editor first so its final flush cannot overwrite fixture setup.
            browser.close()
            browser = None
            pause(200)
            other = col.get_note(note.id)
            other["Front"] += f'<br><img src="{saved.filename}">'
            col.update_note(other)
            fixture.write_text(json.dumps({"nid": note.id, "saved": saved.filename, "strokes": strokes}))
        elif STAGE == "reopen":
            original = json.loads(fixture.read_text())
            note = col.get_note(original["nid"])
            assert drawing_refs("Front", note["Front"])[0].filename == original["saved"]
            browser = real_editor(col, note)
            # Open the second reference via the same picker used by the toolbar.
            from aqt.qt import QInputDialog
            original_picker = QInputDialog.getItem
            QInputDialog.getItem = lambda _parent, _title, _label, choices, *_: (choices[1], True)
            try:
                js(browser.editor.web, "document.getElementById('caliplus_edit').click()")
                board = until(lambda: add_on._editor_board and add_on._editor_board._ready and add_on._editor_board,
                              "Plus reopen toolbar opens the board")
            finally:
                QInputDialog.getItem = original_picker
            assert js(board.web, "document.querySelector('.ad-wl').textContent") == "2", "pen width survived restart"
            loaded = json.loads(js(board.web, "ankiBridge.dump()"))
            assert [{k: v for k, v in s.items() if k != "id"} for s in loaded] == original["strokes"]
            # Delete the isolated first stroke, leaving the other four.
            js(board.web, """(() => {
                const c=document.getElementById('top');
                const e=(type,opts)=>c.dispatchEvent(new PointerEvent(type,{pointerId:1,pointerType:'mouse',button:0,buttons:1,...opts}));
                const strokes=JSON.parse(ankiBridge.dump());
                const xmin=Math.min(...strokes.flatMap(s=>s.p.map(p=>p[0]-s.w)));
                const xmax=Math.max(...strokes.flatMap(s=>s.p.map(p=>p[0]+s.w)));
                const ymin=Math.min(...strokes.flatMap(s=>s.p.map(p=>p[1]-s.w)));
                const ymax=Math.max(...strokes.flatMap(s=>s.p.map(p=>p[1]+s.w)));
                const z=Math.min(1,Math.min(innerWidth/(xmax-xmin),innerHeight/(ymax-ymin))*.85);
                const at={clientX:innerWidth/2+(225-(xmin+xmax)/2)*z,clientY:innerHeight/2+(160-(ymin+ymax)/2)*z};
                window.dispatchEvent(new KeyboardEvent('keydown',{key:'v'}));
                e('pointerdown',at);e('pointerup',{...at,buttons:0});
                window.dispatchEvent(new KeyboardEvent('keydown',{key:'Delete'}));
            })()""")
            after = json.loads(js(board.web, "ankiBridge.dump()"))
            assert [{k: v for k, v in s.items() if k != "id"} for s in after] == original["strokes"][1:]
            assert js(board.web, "ankiBridge.isDirty()")
            assert not js(board.web, "dispatchEvent(new KeyboardEvent('keydown',{key:'z',ctrlKey:true}));ankiBridge.isDirty()")
            assert js(board.web, "dispatchEvent(new KeyboardEvent('keydown',{key:'y',ctrlKey:true}));ankiBridge.isDirty()")
            js(board.web, whole("Update drawing"))
            changed = until(lambda: next((r for r in drawing_refs("Back", col.get_note(note.id)["Back"])
                                         if r.filename != original["saved"]), None), "replacement saved")
            until(lambda: board._target.drawing.filename == changed.filename, "update acknowledgement")
            until(lambda: changed.filename in browser.editor.note["Back"] and editor_image(browser.editor.web, changed.filename),
                  "updated image appears in the live editor")
            actual = col.get_note(note.id)
            assert len(drawing_refs("Back", actual["Back"])) == 1
            assert actual["Back"].startswith("Preserve <b>this text</b>.")
            assert drawing_refs("Front", actual["Front"])[0].filename == original["saved"]
            assert len(json.loads(read_scene(col, changed.filename))) == 4
            assert not col.media.check().missing
            preview = AnkiWebView(parent=mw, title="Cali Plus media test")
            preview.stdHtml(actual["Back"], context=mw.reviewer)
            until(lambda: js(preview, "document.images[0]?.naturalWidth || 0"), "SVG rendered as img")
            browser.close()
            browser = None
            board.hide_panel()
            add_mode(mw, add_on)
            review_tools(mw, add_on, actual)
            tall_drawing_in_preview_and_review(mw)
            png = upstream_png_review(mw, add_on)
            media_cleanup(mw, col.get_note(note.id))
            if endpoint := os.environ.get("CALI_PLUS_TEST_SYNC_URL"):
                media_cleanup_sync(mw, note.id, endpoint)
            fixture.write_text(json.dumps({**original, "updated": changed.filename, "png": png}))
        elif STAGE == "preview":
            editor_raster_preview(mw)
        else:
            github_update(mw, add_on)
        (TEST / f"{STAGE}.result").write_text("PASS", encoding="utf-8")
    except Exception:
        (TEST / f"{STAGE}.result").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        if preview:
            preview.cleanup()
        if browser:
            browser.close()
        QTimer.singleShot(50, aqt.mw.close)


aqt.gui_hooks.profile_did_open.append(lambda: QTimer.singleShot(750, run))
aqt.run()
