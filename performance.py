"""Record blackboard timing locally and export it only to a user-selected file."""
from __future__ import annotations

import ctypes
import json
import os
import platform
import sys
import time
from pathlib import Path

from aqt import appVersion, qt
from aqt.qt import QEvent, QFileDialog, QObject, QStandardPaths, QTimer, Qt
from aqt.utils import askUser, showWarning, tooltip

from .i18n import tr

RECORD_MS = 16000
GUI_SAMPLE_MS = 50


def _architectures() -> tuple[str, str]:
    machine = platform.machine()
    if sys.platform == "win32":
        try:
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.GetCurrentProcess.restype = ctypes.c_void_p
            query = kernel.IsWow64Process2
            query.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_ushort), ctypes.POINTER(ctypes.c_ushort))
            query.restype = ctypes.c_int
            process, native = ctypes.c_ushort(), ctypes.c_ushort()
            if query(kernel.GetCurrentProcess(), ctypes.byref(process), ctypes.byref(native)):
                names = {0x014C: "x86", 0x8664: "x64", 0xAA64: "ARM64"}
                return names.get(process.value or native.value, machine), names.get(native.value, machine)
        except (AttributeError, OSError):
            pass
    return machine, os.environ.get("PROCESSOR_ARCHITEW6432", machine)


def _environment(board) -> dict:
    screen = board.screen()
    process_arch, os_arch = _architectures()
    manifest = Path(__file__).with_name("manifest.json")
    return {
        "plus": json.loads(manifest.read_bytes())["human_version"],
        "anki": appVersion,
        "qt": qt.QT_VERSION_STR,
        "chromium": getattr(qt, "qWebEngineChromiumVersion", lambda: None)(),
        "os": platform.system(),
        "osRelease": platform.release(),
        "windowsBuild": sys.getwindowsversion().build if sys.platform == "win32" else None,
        "processArchitecture": process_arch,
        "osArchitecture": os_arch,
        "screenRefreshHz": round(screen.refreshRate(), 1),
        "screenScale": screen.devicePixelRatio(),
        "screenLogicalPixels": [screen.size().width(), screen.size().height()],
        "windowLogicalPixels": [board.width(), board.height()],
        "translucentWindow": board.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground),
        "acceleratedCanvas2D": board.web.settings().testAttribute(
            qt.QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled
        ),
    }


class PerformanceRecorder(QObject):
    def __init__(self, board):
        super().__init__(board)
        self.board = board
        self.environment = _environment(board)
        self.updates = self.paints = 0
        self.samples: list[float] = []
        self.done = False
        self.started = self.previous_tick = time.perf_counter()
        self.cpu_started = time.process_time()
        self.clock = QTimer(self)
        self.clock.setTimerType(Qt.TimerType.PreciseTimer)
        self.clock.timeout.connect(self._sample)
        self.deadline = QTimer(self)
        self.deadline.setSingleShot(True)
        self.deadline.timeout.connect(self._stop)
        self.reply_timeout = QTimer(self)
        self.reply_timeout.setSingleShot(True)
        self.reply_timeout.timeout.connect(lambda: self._complete(None))
        board.installEventFilter(self)
        board.web.installEventFilter(self)
        board._run(f"CaliPlusPerformance.start({RECORD_MS})")
        self.clock.start(GUI_SAMPLE_MS)
        self.deadline.start(RECORD_MS)

    def eventFilter(self, obj, event):
        if obj is self.board and event.type() == QEvent.Type.UpdateRequest:
            self.updates += 1
        if obj is self.board.web and event.type() == QEvent.Type.Paint:
            self.paints += 1
        return False

    def _sample(self):
        now = time.perf_counter()
        self.samples.append(round((now - self.previous_tick) * 1000, 1))
        self.previous_tick = now

    def _stop(self):
        self._sample()
        self.clock.stop()
        self.board.removeEventFilter(self)
        self.board.web.removeEventFilter(self)
        self.native = {
            "durationMs": round((time.perf_counter() - self.started) * 1000),
            "ankiProcessCpuMs": round((time.process_time() - self.cpu_started) * 1000),
            "guiTimerTargetMs": GUI_SAMPLE_MS,
            "guiTimerIntervalsMs": self.samples,
            "windowUpdateRequests": self.updates,
            "webWidgetPaintEvents": self.paints,
        }
        self.reply_timeout.start(3000)
        self.board._run("CaliPlusPerformance.stop()", self._complete)

    def _complete(self, web):
        if self.done:
            return
        self.done = True
        self.reply_timeout.stop()
        report = {"schemaVersion": 1, "environment": self.environment, "qtGui": self.native,
                  "webEngine": web if isinstance(web, dict) else None}
        downloads = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        default = str(Path(downloads) / "cali-plus-performance.json")
        path, _ = QFileDialog.getSaveFileName(self.board, tr("Save performance report"), default, "JSON (*.json)")
        if path:
            try:
                Path(path).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            except OSError:
                showWarning(tr("Could not save the performance report."), parent=self.board)
        self.deleteLater()


def record_performance(board, parent) -> None:
    if board is None:
        tooltip(tr("Open a blackboard with the drawing you want to test first."), parent=parent)
        return
    if board.findChild(PerformanceRecorder) is not None:
        tooltip(tr("A performance recording is already in progress."), parent=board)
        return
    if not askUser(tr(
        "Record 16 seconds of performance data? After starting, use one finger to pan the blackboard, then scroll up and down with the mouse. "
        "The report contains timings and graphics settings. It does not include card content, ink, or screenshots. You choose where to save it."
    ), parent=board, title=tr("Record blackboard performance…")):
        return
    board.raise_()
    board.activateWindow()
    board.web.setFocus()
    PerformanceRecorder(board)
    tooltip(tr("Recording performance for 16 seconds…"), period=1500, parent=board)
