# Anki-Cali Draw Plus

[简体中文](README.md) · **English** · [Download the latest release](https://github.com/Saner123321/anki-cali-draw-plus/releases/latest) · [Changelog](https://github.com/Saner123321/anki-cali-draw-plus/blob/main/CHANGELOG.md)

Anki-Cali Draw Plus is a desktop Anki handwriting add-on based on Anki-Cali Draw. Write with a stylus on an infinite canvas, save your ink to a card, and reopen it whenever you need to edit. You can also copy strokes to another canvas or note and keep editing them there.

Thanks to enceladcs for developing and sharing Anki-Cali Draw. [Original add-on on AnkiWeb (1205964508)](https://ankiweb.net/shared/info/1205964508) · [Original GitHub repository](https://github.com/enceladcs/anki-cali-draw)

## Plus features

- **Separate pen and touch controls.** Write with a stylus on the infinite canvas and pan with a finger without switching tools.
- **Two-finger gestures.** Pinch to zoom or pan with two fingers on the blackboard.
- **Editable SVG strokes.** Reopen a drawing after inserting it into a card to select, move, or erase individual strokes and keep drawing.
- **Copy and paste editable ink.** Copy a selection or a whole canvas and keep editing the strokes after pasting into another canvas or Anki note.
- **Pen cursor and remembered thickness.** Change the cursor shape and size, or hide it. The canvas remembers the last pen thickness you selected.
- **Editable text, highlighting and filled rectangles.** Use these tools on the blackboard or review overlay, and edit the saved objects individually.

## Install and use

1. Download the `.ankiaddon` file, choose **Tools → Add-ons → Install from file**, then restart Anki. The local add-on ID is `anki_cali_draw_plus`. The same package works with x64 and ARM64 builds of Anki. On a Windows ARM tablet, use the official **Windows 11 (ARM)** build. [Latest Plus release](https://github.com/Saner123321/anki-cali-draw-plus/releases/latest) · [Official Anki downloads](https://apps.ankiweb.net/)
2. In the Add, Edit, or Browse window, click the blackboard icon with an **Anki-Cali Draw Plus** tooltip. Choose **Insert into note** to save the drawing to a field. In the Add window, press **Add** to save the note itself.
3. Right-click a saved drawing in the editor or reviewer and choose **Edit drawing with Plus**. The editor's **Reopen a saved drawing** toolbar button also lists drawings in the note. If an image is referenced more than once, choose which occurrence to update.
4. Under **Tools → Anki-Cali Draw Plus → Settings… → Drawing**, choose a crosshair, dot, hollow circle, or hidden cursor. You can also adjust cursor size and pressure sensitivity. On a touchscreen without a stylus, choose **Draw with a finger**.

The blackboard title bar has controls for settings, minimize, maximize or restore, and close. Use the same toolbar button to restore a minimized blackboard and keep drawing. Settings opens above the blackboard. The blackboard opens by default on the right half of the screen containing the window that launched it. Change this under **Settings → Blackboard → Opens**.

On Windows, drag the blackboard by its title bar to the left or right screen edge and release to fill half the screen. Drag it away to restore its previous size. Under **Settings → Blackboard → Background pattern**, choose **Plain** or **Ruled**. The ruling pans and zooms with the canvas. Saved and copied drawings use the export background setting.

**Use hardware acceleration for the blackboard** is enabled by default under **Settings → Blackboard**. On devices that support WebGL, the blackboard draws with GPU textures. If WebGL is unavailable or the option is turned off, the blackboard caches ink with Canvas2D. Both modes reuse the drawn ink during finger and wheel panning.

Use **Ctrl+wheel** (**Cmd+wheel** on Mac) or pinch to zoom at any time on the blackboard. The wheel pans the canvas on its own. While dragging a selection marquee, you can also hold the pointer at an edge to pan and include offscreen ink.

For a slow blackboard, open the affected drawing and choose **Settings → Blackboard → Record blackboard performance…** from the blackboard's title bar. Pan with a finger and scroll with the mouse. After 16 seconds, choose where to save the local JSON report.

Under **Settings → General → Interface language**, choose **Follow Anki**, **English**, or **简体中文**. By default, Plus uses Simplified Chinese when Anki is set to Chinese and English otherwise. Saving applies the language to open blackboards and preserves their drawings.

Choose **T** to add text. Press Enter for a new line, and Ctrl+Enter or Esc to finish. Double-click a text object with the selection tool to edit it. On the blackboard, T and 9 also select the text tool.

### Copy and paste strokes

- On the blackboard, press `Ctrl+C` or click **Copy** to copy the selected strokes. With nothing selected, this copies the whole drawing. On another Plus blackboard, press `Ctrl+V` or click **Paste editable strokes**. The pasted strokes appear selected in the center of the view, ready to move together or edit individually.
- Paste into an Anki note field to insert an editable image at the caret. To copy a drawing already in a note, right-click it and choose **Copy editable drawing**, then paste it into a blackboard or note field.
- Other apps that accept pasted images can use the clipboard's image preview. The review annotation toolbar also supports copying and pasting editable strokes and has a separate button to copy the card with its annotations as an image.

## Using both add-ons and updating Plus

Plus hides duplicate buttons from the original add-on in the top toolbar and editor by default. The original `1205964508` can stay enabled and receive AnkiWeb updates through **Tools → Add-ons → Check for Updates**. To show both sets of buttons, clear **Hide duplicate buttons from the original Anki-Cali Draw** under **Settings… → Toolbar**.

For Plus updates, choose **Tools → Anki-Cali Draw Plus → Check for updates (GitHub)…**, confirm the installation, and restart Anki. Plus reads the version and checksum from the latest GitHub Release, verifies the package with SHA-256, and uses the Anki installer to preserve local settings. Each device can check for updates independently. If you have version 0.1.0, install the latest GitHub release from file once.

While reviewing, use `Ctrl+Alt+Shift+E` to open the blackboard or `Ctrl+Alt+Shift+D` to open the on-card annotation overlay. In the overlay, dragging with a finger scrolls the card and its ink together. Pinch-to-zoom is available on the blackboard. `Alt+Shift+Z` toggles the drawing tools.

## Drawing format and compatibility

On long notes, the board uses a spatial index to find strokes for selection, erasing and redrawing. When you save, the add-on validates and compresses ink in the background and reports the result.

The note editor caches local bitmap previews of large SVGs for scrolling and typing. The field keeps the original SVG reference so you can reopen the ink for editing. Preview files stay out of Anki media sync.

Choose editable SVG or PNG for new drawings under **Settings → Save to card → Picture → New drawings**. SVG is the default. PNG embeds the drawing model in a raster preview. Updating an existing drawing keeps its format. Plus can reopen ink-only PNGs from the original Blackboard 1.8.0 and Grimoire 1.0.0, including filled shapes and text. Use the original Grimoire to edit drawings with picture layers.

A note field references an SVG in Anki media through a standard `<img>` tag. The original Canvas drawing routines generate the SVG paths. Versioned JSON inside the file stores world coordinates, raw and smoothed stylus pressure, color, width, and stroke type. The desktop editor reads this JSON to restore editable strokes. Other clients can display the SVG as an ordinary image without the drawing add-on.

Since 0.1.12, saving uses losslessly compressed stroke data and more compact SVG paths. Existing SVGs open normally and use the new format on their next save. Keep desktop editing installations on 0.1.12 or later. Mobile clients can still display the SVG directly.

Each revision is written through Anki's media API under a content-based filename. Saving an edit replaces the selected reference, and copies elsewhere can still use the previous revision. After collection and media sync succeed, Plus checks all Plus SVG and PNG drawings, including older files. It moves unreferenced files that are clear of Undo and Redo to Anki's media trash and syncs the removals. Profiles without a sync account check after opening the collection. You can also check manually with **Tools → Anki-Cali Draw Plus → Clean unused Plus drawings…**.

The editor supports Plus SVGs up to 24 MiB. Saving a selection can create a separate drawing. When editing an existing drawing, **Update drawing** saves the whole canvas.

In the default touch mode, fingers navigate the canvas. When the stylus touches down, other touch points leave the current gesture. A 120 ms delay after pen-up helps avoid accidental input. Palm-first contact, drivers that report stylus input as a mouse, and device-specific multitouch behavior still need hardware verification.

## Build and maintain the upstream snapshot

Run `python build.py` to create an installable package. The `upstream/ankiweb` branch holds original release snapshots, starting with 1.3.2. Anki-Cali Draw 1.8.0 is tagged `upstream-1205964508-1796382720`. The `upstream/github` branch preserves the author's Grimoire 1.0.0 source baseline. Adapt verified upstream changes on `main` and rerun the desktop and sync tests.

To release Plus, update `human_version` in `manifest.json` and add notes for that version to `CHANGELOG.md`. Commit and push the matching `vX.Y.Z` tag. GitHub Actions builds the package and publishes that version's notes on GitHub Releases. Original AnkiWeb updates can be installed separately. Bringing their changes into Plus uses the upstream import process.

## License

The repository and `.ankiaddon` package retain the upstream MIT license and copyright notice verbatim, including the `<YOUR NAME>` placeholder in the original notice. [LICENSE](LICENSE)

## Source references

We consulted AnkiDraw for pressure sampling, smoothing, and `touch-action` handling, and Image Editor Enhanced for reopening SVGs, using `write_data()`, and updating image references. Plus uses its own input routing and drawing format. [AnkiDraw source](https://github.com/Rytisgit/Anki-StylusDraw/tree/858f5f4be1a5a9945ae87450460dfc1c75cfb83f/AnkiDraw) · [Image Editor Enhanced source](https://github.com/Ficello/Anki-Image-Editor-Enhanced-Edition-/tree/4675b50cc07e1defb3e8672870a572186aa8d68e)
