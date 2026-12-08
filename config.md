### Anki-Cali Draw – settings

Keys, tablet buttons and pen buttons: **Tools → Anki-Cali Draw → Hotkeys…**.

Open the friendly settings window with **Tools → Anki-Cali Draw → Settings…**, the ⚙ button on the Grimoire / annotation toolbar, or the *Config* button of this add-on.

Advanced keys (for hand-editing `config.json`):

- `save_to_card.paste_mode` – `ask` (choose the field every time) or `field` (always use `target_field`; empty = last field of the note).
- `save_to_card.insert_position` – `end`, `start` or `replace`.
- `save_to_card.export_scale` – size of the picture on the card: `1` = as drawn, `2` = twice as large ... (0.25 – 8).
- `save_to_card.image_html` – HTML inserted; `{filename}` is the stored media file and `{width}` the display width in px.
- `persistence` – `clear_on_next`, `per_card` or `keep`.
- `placement` – `beside`, `overlay` or `remember`.
- `board_opacity` – Grimoire background opacity from `0.0` (fully transparent) to `1.0` (solid); default `0.4`.
- `solid_background` – `true` = always solid (100 %), ignoring `board_opacity`.
- `pressure_enabled`, `pressure_strength` – stylus pressure sensitivity (0-100).
- `finger_action` – what one finger does on a touch screen: `auto` (default: draws until you use a stylus, then pans), `pan` (always pans) or `draw` (always draws). Two fingers always pan and pinch-zoom (in annotation mode they scroll the card).
- `cursor_style` – pen cursor: `cross` (default), `dot` (in the ink colour), `circle`, `size` (a circle as big as the pen), `arrow` (the normal pointer) or `none` (hidden). `cursor_size` – its size in px (8 – 96; not used by `size`, `arrow`, `none`).
- `hotkeys` – `{"board": {action: [keys]}, "annotate": {...}}`, set in the Hotkeys window (Tools → Anki-Cali Draw → Hotkeys…). Missing actions use the defaults; `[]` = no key.
- Default keys only use keys Anki leaves free (Alt + letter / digit, `[` `]`, `K`, Ctrl+Shift+0–5 ...); annotation mode never gets a key Anki uses while reviewing.
- `shortcut` opens / hides Grimoire. Grimoire keeps the pictures you open in this add-on's `user_files/grimoire` folder (the newest 200; saved drawings keep their own copy in the media folder).
- `grid` – grid paper in Grimoire: `none`, `graph` (squares), `hlines`, `vlines` or `dots`; `grid_export` – `true` = also in saved pictures and PDFs. Both are set from the grid menu.
- `pen_buttons` – `{"board": {input: action}, "annotate": {...}}`; inputs `barrel`, `barrel2`, `eraser`, `back`, `forward`; `none` = draw as usual.
- `zen_style` – `writing` (default: tools hide while you draw), `toggle` (tools stay hidden until `zen_shortcut` is pressed) or `off`. The eye button in the toolbar hides/shows the tools manually in any style.
- `favorite_colors` – the five favourite colours (edited from the colour picker in the toolbar).
- `bar_layout` – saved position, size, pinned and closed state of every bar (managed by dragging the bars; reset it from Settings → Toolbar).
- `show_board_button`, `show_annotate_button` – the two icon buttons in Anki's top toolbar.
- `show_editor_button` – the draw button in the card editor (Add / Edit / Browser). It inserts the drawing into the field you were editing.
