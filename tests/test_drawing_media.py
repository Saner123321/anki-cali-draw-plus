import json
import struct
import unittest
import zlib

from drawing_media import compact_clipboard_svg, compact_svg, drawing_refs, embed_png_scene, load_clipboard_svg, load_png_scene, load_scene, media_name


def svg(model):
    return (f'<svg xmlns="http://www.w3.org/2000/svg"><metadata id="cali-draw-plus">'
            f'{json.dumps(model)}</metadata></svg>').encode()


class DrawingMediaTest(unittest.TestCase):
    def test_editable_png_keeps_the_raster_and_exact_model(self):
        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

        base = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">II5B", 1, 1, 8, 6, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(b"\0\xff\xff\xff\xff")) + chunk(b"IEND", b""))
        model = [{"t":"text","c":"#193722","s":"中文\n<&","fs":14.125,"a":.32,"p":[[8.125,9]]},
                 {"t":"pen","c":"auto","w":2,"pen":True,"ps":.7,"p":[[1,2,.314159,.8]]}]
        embedded = embed_png_scene(base, model, 31)
        width, scene = load_png_scene(embedded)
        self.assertEqual((width, json.loads(scene)), (31, model))
        self.assertEqual(embedded[:base.index(b"IEND")-4], base[:-12])
        self.assertTrue(media_name(embedded).endswith(".png"))
        for invalid in (base, embedded[:-1], embedded.replace(b"anki-cali-draw\0\x01\0", b"anki-cali-draw\0\x00\0", 1)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                load_png_scene(invalid)

    def test_reload_raw_and_smoothed_pressure(self):
        pen = {"t": "pen", "c": "auto", "w": 3, "p": [[-10, 20, .2, .2], [5, 25, .5, .8]], "pen": True, "ps": .7}
        markup = svg({"version": 1, "strokes": [pen]})
        self.assertEqual(json.loads(load_scene(markup)), [pen])
        self.assertEqual(media_name(markup), media_name(markup))
        self.assertNotEqual(media_name(svg({"version": 1, "strokes": []})), media_name(markup))

    def test_reject_invalid_format_or_scene(self):
        for data in (b'<svg/>', svg({"version": 2, "strokes": []}),
                     svg({"version": 1, "strokes": [{"t": "arrow", "c": "auto", "w": 3, "p": [[0, 0]]}]}),
                     svg({"version": 1, "strokes": [{"t": "pen", "c": "auto", "w": 3, "p": [[0, 0, .1, 2]]}]})):
            with self.subTest(data=data), self.assertRaises(ValueError):
                load_scene(data)

    def test_lossless_svg_compaction(self):
        stroke = {"t": "pen", "c": "auto", "w": 2, "p": [[-1.23456789012345, 65.43210987654321, .2, .6]] * 100}
        markup = svg({"version": 1, "strokes": [stroke]}).replace(b'<svg ', b'<svg width="80" height="60" ')
        visual = b'<g fill="none"><g stroke="#222"><path d="M0 0Q5 5 10 10" stroke-width="1.25"/></g></g></svg>'
        markup = markup.replace(b'</svg>', visual)
        compact = compact_svg(markup)
        self.assertIn(b'data-encoding="zlib-base64"', compact)
        self.assertLess(len(compact), len(markup) / 2)
        self.assertTrue(compact.endswith(visual))
        self.assertEqual(json.loads(load_clipboard_svg(compact)[1]), [stroke])
        self.assertEqual(compact_svg(compact), compact)
        self.assertEqual(compact_clipboard_svg(markup), (80, compact))
        with self.assertRaises(ValueError):
            load_scene(compact[:-5])
        with self.assertRaises(ValueError):
            load_scene(markup.replace(b"<metadata", b"<g><metadata").replace(b"</metadata>", b"</metadata></g>"))
        with self.assertRaises(ValueError):
            load_scene(compact.replace(b'zlib-base64">', b'zlib-base64">#', 1))

    def test_clipboard_accepts_only_standalone_plus_svg(self):
        data = (b'<svg xmlns="http://www.w3.org/2000/svg" width="80" height="60" viewBox="-5 -6 80 60">'
                b'<metadata id="cali-draw-plus">{"version":1,"strokes":[]}</metadata>'
                b'<g fill="none"><path d="M0 0 L10 10" stroke="#fff"/></g></svg>')
        self.assertEqual(load_clipboard_svg(data), (80, "[]"))
        for modified in (b'<?xml-stylesheet href="https://example.com/file"?>' + data,
                         data.replace(b'<path', b'<path onload="test()"'),
                         data.replace(b'stroke="#fff"', b'stroke="url(https://example.com/file)"'),
                         data.replace(b'width="80"', b'width="99999"'),
                         data.replace(b'</g>', b'<g/></g>')):
            with self.subTest(modified=modified), self.assertRaises(ValueError):
                load_clipboard_svg(modified)

    def test_replace_only_the_selected_occurrence(self):
        old, new = media_name(b"old"), media_name(b"new")
        first = f'<img SRC="{old}" width=180 title=" src=ignore">'
        second = f"<img class='fit' src='{old}'>"
        field = f"题目{first}\n<!-- {second} -->{second}<b>保留</b>"
        a, b = drawing_refs("Back", field)
        self.assertEqual(a.occurrence, 0)
        self.assertEqual(b.replace(field, new), f"题目{first}\n<!-- {second} -->{second.replace(old, new)}<b>保留</b>")
        with self.assertRaises(ValueError):
            b.replace(field + "changed", new)

    def test_unique_reference_survives_surrounding_edits(self):
        old, new = media_name(b"old"), media_name(b"new")
        ref = drawing_refs("Back", f"<img src={old}>")[0]
        self.assertEqual(ref.replace(f"<b>new text</b><img width='80' src={old}>", new),
                         f"<b>new text</b><img width='80' src={new}>")
        with self.assertRaises(ValueError):
            ref.replace(f"<img src={new}>", new)


if __name__ == "__main__":
    unittest.main()
