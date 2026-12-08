### Anki-Cali Draw Plus – settings

Open settings from **Tools → Anki-Cali Draw Plus → Settings…**, the ⚙ button on the blackboard / annotation toolbar, or the add-on's *Config* button.

Advanced keys (for hand-editing `config.json`):

- `save_to_card.paste_mode` – `ask` (choose the field every time) or `field` (always use `target_field`; empty = last field of the note).
- `save_to_card.insert_position` – `end`, `start` or `replace`.
- `save_to_card.export_scale` – size of the picture on the card: `1` = as drawn, `2` = twice as large ... (0.25 – 8).
- `save_to_card.export_format` – `svg` (default) or `png` for new drawings. Updating a saved drawing keeps its format.
- `save_to_card.image_html` – HTML for a new drawing. Include one `<img src="{filename}">`. `{width}` is the display width in pixels. Updating an existing drawing preserves its image attributes and surrounding HTML.
- The default image markup lets tall drawings scroll vertically at their fitted width. Desktop Preview and Review apply the same behavior to older Plus drawings.
- `persistence` – `clear_on_next`, `per_card` or `keep`.
- `placement` – `right_half` (default), `beside`, `overlay` or `remember`.
- `board_opacity` – blackboard opacity from `0.0` (fully transparent) to `1.0` (solid); default `0.4`.
- `board_paper` – `plain` or `ruled`. Saved and copied drawings use the export background setting.
- `hardware_acceleration` – defaults to `true`. Use WebGL ink tiles when available. The blackboard uses cached Canvas2D when WebGL is unavailable or this option is off.
- `solid_background` – `true` = always solid (100 %), ignoring `board_opacity`.
- `pressure_enabled`, `pressure_strength` – stylus pressure sensitivity (0-100).
- `touch_mode` – `pan` (default), `ink` or `auto` (draw with a finger until a stylus is used). Two fingers navigate in each mode. On the annotation overlay, navigation scrolls the card.
- `cursor_shape` – `cross`, `dot`, `ring`, `tip` (follows width), `arrow` or `hidden` for the drawing tools.
- `cursor_size` – drawing cursor size in CSS pixels, from 6 to 96.
- `pen_width` – the last chosen pen thickness, saved locally when you release the slider. The review blackboard, editor blackboard and annotation overlay share this setting.
- `interface_language` – `auto` follows the Anki interface, `en` selects English, and `zh_CN` selects Simplified Chinese.
- `zen_style` – `writing` (default: tools hide while you draw), `toggle` (tools stay hidden until `zen_shortcut` is pressed) or `off`. The eye button in the toolbar hides/shows the tools manually in any style.
- `favorite_colors` – the five favourite colours (edited from the colour picker in the toolbar).
- `show_board_button`, `show_annotate_button` – the two icon buttons in Anki's top toolbar.
- `show_editor_button` – show the new-drawing and reopen-drawing buttons in the card editor (Add / Edit / Browser).
- `hide_upstream_buttons` – hide an original Anki-Cali Draw toolbar button when Plus displays the equivalent. The original add-on continues to receive AnkiWeb updates.
