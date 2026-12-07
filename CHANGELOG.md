# Anki-Cali Draw – Changelog

Newest first. Versions follow the order the features were released.

## 1.8.0
### Added
- **Pan with a finger while you write with the stylus.** Once you have used a stylus, one finger pans the blackboard (no need to pick the Pan tool) and two fingers pinch-zoom. While the stylus touches the screen every finger and palm is ignored, and a finger gesture that was running pauses until you lift it. In annotation mode a finger scrolls the card. *Settings → Drawing → One finger*: draw until I use a stylus (default), always pan, or always draw (two fingers still pan and zoom).
- **Pinch-to-zoom** with two fingers on a touch screen, and with a touchpad pinch. Ctrl + mouse wheel zooms the canvas again inside Anki (Anki's own zoom blocker was swallowing it before it reached the blackboard); Ctrl + wheel over a bar no longer zooms the whole page.
- **Pen cursor options** (*Settings → Drawing → Pen cursor* and *Cursor size*): cross (as before), a dot in the ink colour, a circle, a circle as big as the pen (follows the thickness), the normal mouse pointer, or hidden. Size 8–96 px. Applies to all drawing tools on the blackboard and in annotation mode; the eraser keeps its ring.
- **Text tool** (T button; `T` or `9` on the blackboard). Click where you want to write and type; Enter starts a new line, a click outside, Esc or Ctrl+Enter finishes. The text size follows the thickness slider, the colour follows the colour bar (both can be changed while typing). Click a text with the text tool, or double-click it with the select tool, to edit it; an emptied text is removed. Texts can be moved, resized, rotated, recoloured, erased and exported like everything else. Also in annotation mode.
- **Edit a drawing after it was put into a note.** Every picture saved with *Save to card* / *Insert into note* now carries its drawing inside the PNG file. Right-click the picture in the Add / Edit / Browser editor, or on the card while reviewing, and choose *Anki-Cali Draw: Edit this drawing*: the blackboard opens with the drawing, the button says *Update drawing*, and saving replaces that picture in the note (same place, same other attributes, new width). Undo on the blackboard brings back what was on it before; clearing the board starts a new drawing again.
### Notes
- The drawing is stored as a compressed text chunk inside the PNG, so it syncs with the picture and works on every computer; image viewers and AnkiDroid / AnkiMobile simply ignore it. No extra media files or note fields are created.
- An updated picture gets a new file name (so every device and open card shows the new version); the old file is no longer used and can be removed with *Tools → Check Media*.
- Pictures saved by earlier versions cannot be reopened (they do not contain their drawing); the right-click menu says so.
- New settings: `finger_action`, `cursor_style`, `cursor_size` (see config.md).

## 1.7.2
### Changed
- **The blackboard's *Colours & thickness* bar is now horizontal** (swatches, spectrum button and the thickness slider with its − / + buttons in one row), like the annotation bar. By default it sits centred right below the Tools bar; the colour spectrum opens below it (above it if there is no room).
- The top bars are centred with the full window width, so they stay on one row in narrow windows (they used to wrap early because a bar centred with `left: 50%` could only use half the width).
### Notes
- If you had moved the colours bar before, it keeps its saved position (now horizontal); use *Reset bar positions and sizes* to put it in the new default place.

## 1.7.1
### Changed
- **Resizing a bar now uses − / + buttons instead of dragging.** Hover a bar and its small handle shows `− 100 % +`: each click changes the bar's size by 10 % (hold to keep going, 50 %–250 %), the bar grows and shrinks around its centre, and clicking the percentage resets it to 100 %. The edge and corner drag handles are gone.
- The handle now appears after a short hover (about 0.3 s), so it no longer flashes up when the pointer just passes over a bar.
### Fixed
- **Bars resizing by themselves / jumping to a huge size** (for example when going from the tools bar to the colours bar). The old drag handles scaled a bar by the pointer distance relative to the bar's width, so a few pixels of movement on a narrow bar such as the colours bar scaled it to the maximum, and a lost pen release could leave a bar following the pointer. That mechanism no longer exists.
- Moving a bar is safer too: a mouse released outside the window, a cancelled stylus drag or a lost pointer capture all end the move immediately.

## 1.7.0
### Added
- **+ / − buttons on every thickness bar** (blackboard and annotation mode). One click changes the pen thickness by 1; hold a button to keep stepping; with strokes selected they change those strokes too. Works with mouse and stylus. On the blackboard the + sits above the slider and the − below it; in annotation mode the − is on the left and the + on the right.
### Removed
- **The screen colour picker (eyedropper) is gone completely** – the pipette button in the colour spectrum, the magnifier window and all code that belonged to it. The colour spectrum, the hex field and your 5 favourite colours work exactly as before.
### Notes
- Nothing else changed: bars, zen mode, pressure, select / resize / rotate, settings and saved layouts are as in 1.6.1.

## 1.6.1
### Fixed
- *(Screen eyedropper, removed in 1.7.0)* **Blackboard colour spectrum + screen eyedropper (mouse and stylus).** The spectrum could end up closed after picking a colour. It now stays open the whole time (only invisible while you pick), so you can pick colour after colour without re-opening it. While picking, clicks and pen taps on the board cannot draw a dot or close anything (and for one second afterwards, to absorb stray events). Nothing hides and re-shows the window any more: a see-through board fades its tools and background, a solid board is moved out of the way and back.
- *(Screen eyedropper, removed in 1.7.0)* **Pen taps now pick colours.** The picker listens to pen (tablet) events across the whole app, not only to the mouse, and swallows them so they never reach the drawing underneath. Same in annotation mode.
### Changed
- *(Replaced in 1.7.1)* **Resize works from the whole bar.** Every edge and every corner of a bar was a resize handle; dragging scaled the whole bar around the opposite side.

## 1.6.0
### Added
- **Every bar is its own panel.** Blackboard: *Tools*, *Colours & thickness*, *Copy / Save*, *Zoom*. Annotation mode: *Tools*, *Colours & thickness*, *Actions* (the single toolbar was split into three). Hover a bar and use the small handle above it to **move** it, **keep it on top** (pin) or **close** it, and to **resize** it *(resizing by dragging was replaced by − / + buttons in 1.7.1)*. Positions, sizes, pinned and closed states are remembered between sessions.
- A small **bars button** (grid icon, top-left corner) lists all bars so you can show or hide each one, and reset the layout. **Settings → Toolbar** has a *Reset bar positions and sizes* button as well.
### Changed
- **New default position: bottom right.** The blackboard's Copy / Save bar and the annotation bars now start in the bottom-right corner (they used to be bottom-centre).
### Fixed
- *(Screen eyedropper, removed in 1.7.0)* **Screen eyedropper on the blackboard:** after picking a pixel the colour spectrum was closed, so you could not pick again. A see-through blackboard is now faded out by the page while you pick (the window is no longer hidden and re-shown), stray clicks while it comes back are ignored, and the spectrum re-opens showing the picked colour. A solid blackboard is still hidden while picking, with the same safe re-opening.
### Notes
- Layouts are stored in the `bar_layout` setting; resetting clears it. Moving a bar never triggers the "restart Anki" popup.

## 1.5.1
### Fixed
- *(Screen eyedropper, removed in 1.7.0)* **Screen eyedropper could not pick a colour on Linux** (the magnifier and hex value showed but clicking did nothing). The picker was rewritten without full-screen overlay windows: one small magnifier window now grabs the mouse and keyboard, the same technique Qt's own colour dialog uses, so it works the same on Linux and Windows.
### Changed
- The magnifier is live (it sees the real screen as you move). Left click picks, Esc or right click cancels, arrow keys move the pointer by one pixel, Enter picks the pixel under the pointer.
- If the system refuses to hand over the mouse, you get a message instead of a stuck cursor; the picker also gives up by itself after 90 seconds.

## 1.5.0
### Added
- **Screen colour picker (eyedropper)** *(removed again in 1.7.0)*. The spectrum picker now has a pipette button: the screen freezes, a magnifier follows the pointer and shows the pixel's hex value, click to pick, Esc or right-click to cancel. Works in the blackboard and in annotation mode, on every connected screen. A picked colour can be saved as one of your 5 favourites.
- `CHANGELOG.md` (this file).
### Notes
- Not available on Wayland (Linux apps may not capture the screen there). On macOS, Anki needs the *Screen Recording* permission, otherwise only the wallpaper is captured.

## 1.4.3
### Changed
- Removed keyboard-shortcut hints from tool names, tooltips, the top-toolbar buttons, the editor button and the Tools menu entries. The shortcuts are still configurable in Settings; they are now plain keyboard shortcuts instead of menu-item shortcuts, so Qt no longer prints them next to the menu names.
- The editor draw button no longer registers its own shortcut.

## 1.4.2
### Changed
- The faint "show tools" eye that stays in the corner during zen mode is now red at 40 % opacity (full opacity on hover).

## 1.4.1
### Added
- **Eye button** for zen mode in the blackboard and annotation toolbars. A faint eye stays in the corner while the tools are hidden, so you can always bring them back (also on touch screens).
- Saving settings now **always shows a popup asking you to restart Anki** when something changed, listing what changed.
### Changed
- **"Hide the tools while I'm writing" is the default zen mode.** (Internal setting renamed to `zen_style`, so everyone starts with the new default.)
- The clear-all (trash) button moved from the bottom bar to the top toolbar of the blackboard.

## 1.4.0
### Added
- **Stylus pressure sensitivity** (on/off and strength in Settings → Drawing).
- **Zen mode** – hide every tool and the title bar: until a shortcut is pressed, or only while writing. New zen shortcut.
- **Pen-thickness slider** in the blackboard and the annotation toolbar.
- **Colour spectrum picker** with hex entry and **5 favourite colours** (shared by the blackboard and annotation mode; right-click a favourite to replace it).
- **Resize and rotate** for the Select tool (handles around the selection; Shift = free resize / 15° rotation steps).
- Select / move now also recolours and changes the thickness of the selection.
### Changed
- Settings now apply immediately where possible (theme, shortcuts, pressure, zen, colours, placement, opacity ...).
- Eraser has its own ring cursor and a proper eraser icon; every drawing tool shares one crosshair cursor.
### Fixed
- Black bars behind tooltips on the see-through blackboard (tooltips are now drawn inside the page instead of by the OS).
- Works on older Anki / Chromium versions (no newer web features used).
- Picker popover and vertical slider rendering problems.

## 1.3.1
### Fixed
- Stylus drawing produced only dots: some pen drivers report "no button pressed" while touching. Pen and touch strokes are no longer cut off; the "released outside the window" safety net applies to the mouse only.

## 1.3.0
### Added
- **Select tool** in the blackboard: select (click, drag a box, Shift-click), move, delete, recolour; **Save to card / Insert into note / Copy PNG** use only the selection when there is one.
- **Zoom 0.25× – 100×** with −/+ buttons, a slider, fit-to-drawing, Ctrl+scroll / pinch. New strokes keep the thickness you picked at any zoom.
- **Select / move** tool in annotation mode.
- Blackboard opacity default **40 %**, plus a *Solid blackboard (100 %)* option.
### Fixed
- "Size 2x / 3x / 4x" had no effect: the setting is now applied immediately and saved pictures get an explicit width (1× = as drawn, up to 8×).
- The zoom control snapped back to the start position.
- Strokes kept drawing after the mouse left the window or the toolbar.

## 1.2.2
### Changed
- Blackboard opacity range is 0 % (fully transparent) – 100 % (solid); the range is shown in Settings.

## 1.2.1
### Fixed
- Blackboard opacity did nothing on most systems: the page is now faded instead (see-through window), ink and tools stay solid.

## 1.2.0
### Added
- **Use the blackboard while editing a note** (Add, Edit Current, Browser): a draw button in the editor toolbar; *Insert into note* puts the drawing into the field you were editing.

## 1.1.0
### Added
- **Settings window** (Tools → Anki-Cali Draw → Settings, the ⚙ buttons, or the add-on's Config button).
- **Where to paste:** ask every time, or always a chosen field; insert at the end / start / replace.
- Separate show/hide switch for each top-toolbar button; compact icons.

## 1.0.0 – First release
- **Blackboard:** frameless scratchpad window beside the card – pen (stylus pressure), line, arrow, rectangle, ellipse, eraser, pan, undo/redo, light/dark theme.
- **Copy PNG** to the clipboard and **Save to card** (attaches the drawing to a field of the current note).
- **Annotate on card:** draw directly on top of the card – pen, highlighter, shapes, eraser, an *interact* mode, copy the card with your annotations.
- Persistence modes: clear after rating, remember per card, or keep.
- Two icon buttons in Anki's top toolbar; configurable shortcuts.

## Upgrade notes
- Settings renamed over time (`opacity` → `board_opacity` / `solid_background`, `zen_mode` → `zen_style`); old keys are ignored so that the new defaults apply.
- The default picture HTML now contains `{width}`; older saved templates without it are upgraded automatically.
