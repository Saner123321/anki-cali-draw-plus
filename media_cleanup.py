"""Collect obsolete Plus files through Anki's recoverable media trash."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from urllib.parse import unquote

from aqt import dialogs, mw
from aqt.operations import QueryOp
from aqt.qt import QTimer
from aqt.utils import askUser, tooltip

from .drawing_media import MEDIA_NAME
from .i18n import tr

_OBSOLETE = "caliPlusObsoleteDrawings"
_log = logging.getLogger(__name__)


def queue_media_check(*filenames: str) -> None:
    names = set(mw.pm.profile.get(_OBSOLETE, []))
    names.update(name for name in filenames if MEDIA_NAME.fullmatch(name))
    mw.pm.profile[_OBSOLETE] = sorted(names)


def find_unused(col, candidates: set[str] | None = None) -> set[str]:
    if candidates is not None and not candidates:
        return set()
    unused = {name for name in col.media.check().unused if MEDIA_NAME.fullmatch(name)}
    if candidates is not None:
        unused.intersection_update(candidates)
    if not unused:
        return unused
    # Protect filenames in links, templates and deck descriptions too.
    note_fields = col.db.list("select flds from notes where flds like '%cali-plus-%'")
    sources = (*note_fields, json.dumps(col.models.all()), json.dumps(col.decks.all()))
    for source in sources:
        unused.difference_update(MEDIA_NAME.findall(unquote(source)))
    return unused


def trash_unused(col, candidates: set[str] | None = None) -> int:
    unused = find_unused(col, candidates)
    if unused:
        col.media.trash_files(sorted(unused))
    return len(unused)


def _editor_is_open() -> bool:
    return any(dialogs.getInstance(name) is not None for name in ("AddCards", "Browser", "EditCurrent"))


def _cleanup_is_safe(show_message=False) -> bool:
    if _editor_is_open():
        if show_message:
            tooltip(tr("Close the Add, Browse or Edit windows before cleaning unused drawings."))
        return False
    if mw.media_syncer.is_syncing():
        if show_message:
            tooltip(tr("Wait for media sync to finish before cleaning unused drawings."))
        return False
    return True


def cleanup_menu() -> None:
    col = mw.col
    if col is None or not _cleanup_is_safe(show_message=True):
        return
    recent = set(mw.pm.profile.get(_OBSOLETE, []))

    def scan(current):
        names = find_unused(current) - recent
        folder = Path(current.media.dir())
        return names, sum((folder / name).stat().st_size for name in names)

    def scanned(result):
        if mw.col is not col:
            return
        names, size = result
        if not names:
            tooltip(tr("No unused Plus drawings found."))
            return
        if not askUser(tr("Move {count} unused Plus drawings ({size} MiB) to Anki's media trash?",
                          count=len(names), size=f"{size / 1048576:.1f}"), parent=mw, defaultno=True):
            return
        if mw.col is not col or not _cleanup_is_safe(show_message=True):
            return
        QueryOp(parent=mw, op=lambda current: trash_unused(current, names) if current is col else 0,
                success=lambda count: tooltip(tr("Moved {count} unused Plus drawings to media trash.", count=count))
                ).with_progress().run_in_background()

    QueryOp(parent=mw, op=scan, success=scanned).with_progress().run_in_background()


def cleanup_previous_session() -> None:
    """Give the previous session's Undo history time to expire before checking its old revisions."""
    col = mw.col
    if col is None:
        return
    profile = mw.pm.profile
    candidates = {name for name in profile.get(_OBSOLETE, []) if MEDIA_NAME.fullmatch(name)}
    if not candidates:
        return

    def cleaned(_count):
        if mw.col is col:
            profile[_OBSOLETE] = sorted(set(profile.get(_OBSOLETE, [])) - candidates)

    def run():
        if mw.col is not col:
            return
        if not _cleanup_is_safe():
            QTimer.singleShot(15000, run)
            return

        def failed(exc):
            _log.warning("Could not clean old Plus drawings: %s", exc)

        QueryOp(parent=mw, op=lambda current: trash_unused(current, candidates) if current is col else 0,
                success=cleaned).failure(failed).run_in_background()

    QTimer.singleShot(3000, run)
