"""Hotkeys window (Tools -> Anki-Cali Draw -> Hotkeys...): keyboard keys, tablet buttons and
stylus / mouse buttons for Grimoire and for annotation mode.

Tablet buttons (ExpressKeys, ring, ...) are not visible to Anki directly: the tablet driver turns
them into key presses. Set a button to send a key in the driver (F13-F24 are good choices, nothing
else uses them), then click a box here and press the tablet button.
"""
from __future__ import annotations

import json
from typing import Callable, Optional

from aqt import mw
from aqt.qt import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QKeySequence,
    QKeySequenceEdit,
    QLabel,
    QScrollArea,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from aqt.utils import showWarning

from .blackboard import (
    ACTIONS,
    ADDON,
    DEFAULT_HOTKEYS,
    DEFAULT_PEN_BUTTONS,
    HOLD_TOOLS,
    PEN_INPUTS,
    actions_for,
    get_config,
    get_hotkeys,
    get_pen_buttons,
)

KINDS = (("board", "Grimoire"), ("annotate", "Annotation mode"))
GLOBAL_KEYS = (
    ("shortcut", "Open / hide Grimoire", "Ctrl+Shift+E"),
    ("annotate_shortcut", "Start / stop annotation mode", "Ctrl+Shift+D"),
    ("zen_shortcut", "Zen mode (hide / show all tools)", "Alt+Z"),
)

CONFLICT_BOX = "QKeySequenceEdit, QKeySequenceEdit QLineEdit { border: 2px solid #e03131; background-color: rgba(224, 49, 49, 0.18); }"
CONFLICT_LABEL = "color: #e03131; font-weight: bold;"


def _hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet("color: gray;")
    return label


def _seq(text: str):
    """A QKeySequence from portable text ("Ctrl+Z, F13" = two keys)."""
    try:
        return QKeySequence.fromString(text, QKeySequence.SequenceFormat.PortableText)
    except AttributeError:
        return QKeySequence(text)


def key_list(edit) -> list:
    """Every key pressed into a box (up to four; each one triggers the action)."""
    seq = edit.keySequence()
    try:
        out = []
        for i in range(seq.count()):
            one = QKeySequence(seq[i]).toString(QKeySequence.SequenceFormat.PortableText)
            if one and one not in out:
                out.append(one)
        return out
    except (AttributeError, TypeError):
        text = seq.toString(QKeySequence.SequenceFormat.PortableText)
        return [k.strip() for k in text.split(", ") if k.strip()]


def _key_box(keys: list):
    edit = QKeySequenceEdit()
    edit.setKeySequence(_seq(", ".join(keys)))
    return edit


def _clear_button(edit) -> QToolButton:
    b = QToolButton()
    b.setText("✕")
    b.setAccessibleName("No key")
    b.setToolTip("No key")
    b.clicked.connect(lambda *_: edit.clear())
    return b


class HotkeysDialog(QDialog):
    def __init__(self, parent: QWidget, on_saved: Optional[Callable[[dict, dict], None]] = None) -> None:
        super().__init__(parent)
        self._on_saved = on_saved
        self.setWindowTitle("Anki-Cali Draw - Hotkeys")
        self.setMinimumWidth(620)
        self.setMinimumHeight(560)
        self.keys: dict = {}  # (kind, action) -> QKeySequenceEdit
        self.pens: dict = {}  # (kind, input) -> QComboBox
        self.globals: dict = {}  # config key -> QKeySequenceEdit
        self._row_label: dict = {}  # QKeySequenceEdit -> the QLabel naming its row
        self._conflict_note = QLabel()
        self._conflict_note.setWordWrap(True)
        self._conflict_note.setStyleSheet(CONFLICT_LABEL)
        self._conflict_note.hide()

        tabs = QTabWidget()
        tabs.addTab(self._tab_keys(), "Keyboard && tablet buttons")
        tabs.addTab(self._tab_pen(), "Stylus && mouse buttons")
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.RestoreDefaults
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(self._restore)
        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        layout.addWidget(buttons)
        self._load()

    # ------------------------------------------------------------------ tabs
    def _tab_keys(self) -> QWidget:
        inner, grid = QWidget(), QGridLayout()
        inner.setLayout(grid)
        row = 0
        grid.addWidget(QLabel("<b>Anywhere in Anki</b>"), row, 0, 1, 5)
        row += 1
        for key, label, _default in GLOBAL_KEYS:
            edit = QKeySequenceEdit()
            self.globals[key] = edit
            row_label = QLabel(label)
            self._row_label[edit] = row_label
            grid.addWidget(row_label, row, 0)
            grid.addWidget(edit, row, 1)
            grid.addWidget(_clear_button(edit), row, 2)
            row += 1
        grid.addWidget(QLabel("<b>While drawing</b>"), row, 0)
        grid.addWidget(QLabel("<b>Grimoire</b>"), row, 1)
        grid.addWidget(QLabel("<b>Annotation mode</b>"), row, 3)
        row += 1
        for action, label, where in ACTIONS:
            row_label = QLabel(label)
            grid.addWidget(row_label, row, 0)
            for col, (kind, _title) in ((1, KINDS[0]), (3, KINDS[1])):
                if ("b" if kind == "board" else "a") not in where:
                    grid.addWidget(QLabel("-"), row, col)
                    continue
                edit = QKeySequenceEdit()
                self.keys[(kind, action)] = edit
                self._row_label[edit] = row_label
                grid.addWidget(edit, row, col)
                grid.addWidget(_clear_button(edit), row, col + 1)
            row += 1
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(inner)
        w, lay = QWidget(), QVBoxLayout()
        w.setLayout(lay)
        lay.addWidget(_hint(
            "Click a box and press a key or key combination. You can press up to four keys into one box; each of them works. "
            "Tablet buttons: in your tablet's driver settings, make the button send a key (F13 to F24 are good, nothing else uses them), "
            "then click a box here and press the tablet button. The x button removes the keys."
        ))
        lay.addWidget(self._conflict_note)
        lay.addWidget(scroll)
        for edit in self._row_label:
            edit.keySequenceChanged.connect(lambda *_: self._mark_conflicts())
        lay.addWidget(_hint(
            "Annotation mode runs inside Anki's review screen: keys that Anki uses while reviewing (Space, 1-4, E, Ctrl+Z ...) "
            "stay with Anki, so pick other keys there (for example F13-F24 or Alt + a letter)."
        ))
        return w

    def _tab_pen(self) -> QWidget:
        w, lay = QWidget(), QVBoxLayout()
        w.setLayout(lay)
        grid = QGridLayout()
        grid.addWidget(QLabel("<b>Button</b>"), 0, 0)
        grid.addWidget(QLabel("<b>Grimoire</b>"), 0, 1)
        grid.addWidget(QLabel("<b>Annotation mode</b>"), 0, 2)
        for r, (name, label) in enumerate(PEN_INPUTS, start=1):
            grid.addWidget(QLabel(label), r, 0)
            for col, (kind, _title) in enumerate(KINDS, start=1):
                box = QComboBox()
                box.addItem("Nothing special (draw as usual)", "none")
                for action, alabel, _where in actions_for(kind):
                    if action == "tool:last":
                        continue
                    tool = action[5:] if action.startswith("tool:") else ""
                    box.addItem(alabel + (" - while held" if tool in HOLD_TOOLS else ""), action)
                self.pens[(kind, name)] = box
                grid.addWidget(box, r, col)
        lay.addLayout(grid)
        lay.addWidget(_hint(
            "\"While held\": press the button (or turn the pen around) and draw - that stroke uses this tool, then the pen goes back to "
            "the tool you had. Other actions happen once when you press the button. Many tablet drivers make the pen's side button act "
            "as a right click or a middle click; if a button does nothing here, set it to \"right click\" or \"middle click\" in the "
            "driver, or make it send a key and set that key on the other tab. The middle mouse button always pans Grimoire."
        ))
        lay.addStretch(1)
        return w

    # ----------------------------------------------------------- load/collect
    def _load(self, defaults: bool = False) -> None:
        cfg = (mw.addonManager.addonConfigDefaults(ADDON) or {}) if defaults else get_config()
        for key, _label, default in GLOBAL_KEYS:
            self.globals[key].setKeySequence(_seq(cfg.get(key, default)))
        for (kind, action), edit in self.keys.items():
            keys = DEFAULT_HOTKEYS[kind].get(action, []) if defaults else get_hotkeys(kind).get(action, [])
            edit.setKeySequence(_seq(", ".join(keys)))
        for (kind, name), box in self.pens.items():
            value = DEFAULT_PEN_BUTTONS[kind].get(name, "none") if defaults else get_pen_buttons(kind).get(name, "none")
            idx = box.findData(value)
            box.setCurrentIndex(idx if idx >= 0 else 0)
        self._mark_conflicts()

    def _mark_conflicts(self) -> None:
        """Paint every box (and its row name) red whose key is also used by another action in the
        same place - the same rule as problems(), but live while you edit."""
        labels = {a[0]: a[1] for a in ACTIONS}
        names = {k: label for k, label, _d in GLOBAL_KEYS}
        clash: dict = {}  # QKeySequenceEdit -> set of messages
        keys: set = set()  # every clashing key (lower case)
        for kind, title in KINDS:
            seen: dict = {}  # lower-case key -> [(edit, action name, key as typed)]
            for key, edit in self.globals.items():
                for k in key_list(edit)[:1]:  # a global shortcut keeps only its first key
                    seen.setdefault(k.lower(), []).append((edit, names[key], k))
            for (k_kind, action), edit in self.keys.items():
                if k_kind != kind:
                    continue
                for k in key_list(edit):
                    seen.setdefault(k.lower(), []).append((edit, labels.get(action, action), k))
            for lower, users in seen.items():
                if len(users) < 2:
                    continue
                keys.add(lower)
                for edit, name, k in users:
                    others = [n for e, n, _k in users if e is not edit]
                    clash.setdefault(edit, set()).add(f'{title}: "{k}" is also used for {" and ".join(others)}')
        bad_labels = set()
        for edit, row_label in self._row_label.items():
            msgs = clash.get(edit)
            edit.setStyleSheet(CONFLICT_BOX if msgs else "")
            edit.setToolTip("\n".join(sorted(msgs)) if msgs else "")
            if msgs:
                bad_labels.add(row_label)
        for row_label in set(self._row_label.values()):
            row_label.setStyleSheet(CONFLICT_LABEL if row_label in bad_labels else "")
        if keys:
            self._conflict_note.setText(
                f"{len(keys)} key{'s are' if len(keys) > 1 else ' is'} used for more than one action (marked in red; "
                "point at a red box to see what it clashes with). Change them before saving."
            )
        self._conflict_note.setVisible(bool(keys))

    def _collect(self) -> dict:
        cfg = dict(get_config())
        for key, _label, _default in GLOBAL_KEYS:
            keys = key_list(self.globals[key])
            cfg[key] = keys[0] if keys else ""
        hotkeys: dict = {kind: {} for kind, _t in KINDS}
        for (kind, action), edit in self.keys.items():
            hotkeys[kind][action] = key_list(edit)
        pens: dict = {kind: {} for kind, _t in KINDS}
        for (kind, name), box in self.pens.items():
            pens[kind][name] = box.currentData() or "none"
        cfg["hotkeys"] = hotkeys
        cfg["pen_buttons"] = pens
        return cfg

    def problems(self, cfg: dict) -> list:
        """Keys used twice in the same place (they could only do one thing)."""
        labels = {a[0]: a[1] for a in ACTIONS}
        out = []
        glob = [(cfg.get(k) or "", label) for k, label, _d in GLOBAL_KEYS]
        for kind, title in KINDS:
            seen: dict = {}
            for key, label in glob:
                if key:
                    seen.setdefault(key.lower(), []).append(label)
            for action, keys in cfg["hotkeys"][kind].items():
                for key in keys:
                    seen.setdefault(key.lower(), []).append(labels.get(action, action))
            for key, users in seen.items():
                if len(users) > 1:
                    out.append(f'{title}: "{key.upper() if len(key) <= 3 else key.title()}" is used for {" and ".join(users)}')
        return sorted(set(out))

    # --------------------------------------------------------------- actions
    def _restore(self) -> None:
        self._load(defaults=True)

    def _save(self) -> None:
        cfg = self._collect()
        clashes = self.problems(cfg)
        if clashes:
            showWarning("Each key can only do one thing:\n\n" + "\n".join(clashes), parent=self)
            return
        old = json.loads(json.dumps(get_config()))
        mw.addonManager.writeConfig(ADDON, cfg)
        if self._on_saved:
            self._on_saved(old, cfg)
        self.accept()
