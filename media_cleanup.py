"""Collect unreferenced Plus files through Anki's recoverable media trash."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from urllib.parse import unquote

from anki.sync import SyncStatus
from aqt import dialogs, mw
from aqt.operations import QueryOp
from aqt.qt import QTimer
from aqt.utils import askUser, tooltip, tr as anki_tr

from .drawing_media import MEDIA_NAME
from .i18n import tr

_OBSOLETE = "caliPlusObsoleteDrawings"
_log = logging.getLogger(__name__)
_cleanup_ticket = None
_cleanup_sync_col = None


def queue_media_check(*filenames: str) -> None:
    names = set(mw.pm.profile.get(_OBSOLETE, []))
    names.update(name for name in filenames if MEDIA_NAME.fullmatch(name))
    mw.pm.profile[_OBSOLETE] = sorted(names)


def find_unused(col, candidates: set[str] | None = None) -> set[str]:
    # Most syncs leave no orphans. Exclude references before asking Anki
    # for a full media check, which also scans every unrelated media file.
    if candidates is None:
        with os.scandir(col.media.dir()) as entries:
            unused = {entry.name for entry in entries
                      if MEDIA_NAME.fullmatch(entry.name) and entry.is_file(follow_symlinks=False)}
    else:
        unused = {name for name in candidates if MEDIA_NAME.fullmatch(name)}
    if not unused:
        return set()
    fields = col.db.list("select flds from notes where instr(flds, 'cali-plus-') > 0")
    for source in fields:
        unused.difference_update(MEDIA_NAME.findall(unquote(source)))
        if not unused:
            return set()
    for records in (col.models.all, col.decks.all):
        unused.difference_update(MEDIA_NAME.findall(unquote(json.dumps(records()))))
        if not unused:
            return set()
    # Keep Anki's own media parser as the final authority before moving files.
    return unused.intersection(col.media.check().unused)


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
    if not mw.pm.sync_auth():
        _schedule_cleanup()


def cleanup_after_media_sync(progress: str) -> None:
    global _cleanup_sync_col
    # The start/stop hook also fires after a failed or cancelled sync.
    complete = progress == anki_tr.sync_media_complete()
    if complete or progress in (anki_tr.sync_media_failed(), anki_tr.sync_media_aborted()):
        followup = _cleanup_sync_col is not None and _cleanup_sync_col is mw.col
        _cleanup_sync_col = None
        if followup:
            return
    if complete and mw.pm.media_syncing_enabled():
        auth = mw.pm.sync_auth()
        if auth:
            _schedule_cleanup(auth)


def _schedule_cleanup(auth=None) -> None:
    global _cleanup_ticket
    col = mw.col
    if col is None:
        return
    profile = mw.pm.profile
    candidates = {name for name in profile.get(_OBSOLETE, []) if MEDIA_NAME.fullmatch(name)}
    ticket = _cleanup_ticket = object()

    def clean(current):
        if current is not col:
            return None
        # A normal collection sync can clear history. Media-only and no-op syncs may not.
        undo = current.undo_status()
        if undo.undo or undo.redo:
            return None
        if auth is not None and current.sync_status(auth).required != SyncStatus.NO_CHANGES:
            return None
        return trash_unused(current)

    def cleaned(count):
        global _cleanup_sync_col
        if count is None or mw.col is not col:
            return
        profile[_OBSOLETE] = sorted(set(profile.get(_OBSOLETE, [])) - candidates)
        if count:
            tooltip(tr("Moved {count} unused Plus drawings to media trash.", count=count), parent=mw)
        if count and auth is not None and mw.pm.sync_auth() == auth and not mw.media_syncer.is_syncing():
            _cleanup_sync_col = col
            mw.media_syncer.start()

    def run():
        if mw.col is not col or _cleanup_ticket is not ticket or mw.pm.sync_auth() != auth:
            return
        if not _cleanup_is_safe():
            QTimer.singleShot(5000, run)
            return

        def failed(exc):
            _log.warning("Could not clean old Plus drawings: %s", exc)

        QueryOp(parent=mw, op=clean, success=cleaned).failure(failed).run_in_background()

    QTimer.singleShot(500 if auth is not None else 3000, run)
