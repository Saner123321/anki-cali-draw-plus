"""Use Windows monitor and window rectangles in physical pixels."""
from __future__ import annotations

from ctypes import POINTER, Structure, WinDLL, byref, c_int, c_ssize_t, sizeof
from ctypes.wintypes import BOOL, DWORD, HANDLE, HWND, POINT, RECT, UINT
from typing import NamedTuple


class _MonitorInfo(Structure):
    _fields_ = [("size", DWORD), ("monitor", RECT), ("work", RECT), ("flags", DWORD)]


_user32 = WinDLL("user32")
_get_cursor = _user32.GetCursorPos
_get_cursor.argtypes = (POINTER(POINT),)
_get_cursor.restype = BOOL
_monitor_from_point = _user32.MonitorFromPoint
_monitor_from_point.argtypes = (POINT, DWORD)
_monitor_from_point.restype = HANDLE
_monitor_from_window = _user32.MonitorFromWindow
_monitor_from_window.argtypes = (HWND, DWORD)
_monitor_from_window.restype = HANDLE
_get_monitor_info = _user32.GetMonitorInfoW
_get_monitor_info.argtypes = (HANDLE, POINTER(_MonitorInfo))
_get_monitor_info.restype = BOOL
_get_window_rect = _user32.GetWindowRect
_get_window_rect.argtypes = (HWND, POINTER(RECT))
_get_window_rect.restype = BOOL
_set_window_pos = _user32.SetWindowPos
_set_window_pos.argtypes = (HWND, HWND, c_int, c_int, c_int, c_int, UINT)
_set_window_pos.restype = BOOL
mouse_message_info = _user32.GetMessageExtraInfo
mouse_message_info.argtypes = ()
mouse_message_info.restype = c_ssize_t

_dwm = WinDLL("dwmapi")
_set_dwm_attribute = _dwm.DwmSetWindowAttribute
_set_dwm_attribute.argtypes = (HWND, DWORD, POINTER(c_int), DWORD)
_set_dwm_attribute.restype = c_int

_SNAP_EDGE = 18
_MONITOR_DEFAULTTONULL = 0
_KEEP_WINDOW_ORDER = 0x0004 | 0x0010 | 0x0200  # NoZOrder, NoActivate, NoOwnerZOrder

Bounds = tuple[int, int, int, int]


class SnapTarget(NamedTuple):
    bounds: Bounds
    edge: int
    top: int
    bottom: int


def _cursor_position() -> POINT | None:
    point = POINT()
    return point if _get_cursor(byref(point)) else None


def monitor_info(point: POINT) -> _MonitorInfo | None:
    monitor = _monitor_from_point(point, _MONITOR_DEFAULTTONULL)
    return _monitor_info(monitor)


def _monitor_info(monitor) -> _MonitorInfo | None:
    info = _MonitorInfo(size=sizeof(_MonitorInfo))
    return info if monitor and _get_monitor_info(monitor, byref(info)) else None


def right_half(hwnd: int) -> Bounds | None:
    info = _monitor_info(_monitor_from_window(hwnd, 2))  # MONITOR_DEFAULTTONEAREST
    if info is None:
        return None
    work = info.work
    return (work.left + work.right) // 2, work.top, work.right, work.bottom


def current_target(previous: SnapTarget | None = None) -> SnapTarget | None:
    point = _cursor_position()
    if point is None:
        return None
    # Keep the preview steady when the pointer crosses a shared monitor edge by a few pixels.
    if previous and previous.top <= point.y < previous.bottom and abs(point.x - previous.edge) < _SNAP_EDGE:
        return previous
    info = monitor_info(point)
    if info is None:
        return None
    monitor, work = info.monitor, info.work
    middle = (work.left + work.right) // 2
    if point.x < monitor.left + _SNAP_EDGE:
        return SnapTarget((work.left, work.top, middle, work.bottom), monitor.left, monitor.top, monitor.bottom)
    if point.x >= monitor.right - _SNAP_EDGE:
        return SnapTarget((middle, work.top, work.right, work.bottom), monitor.right, monitor.top, monitor.bottom)
    return None


def window_bounds(hwnd: int) -> Bounds | None:
    rect = RECT()
    if _get_window_rect(hwnd, byref(rect)):
        return rect.left, rect.top, rect.right, rect.bottom
    return None


def set_bounds(hwnd: int, bounds: Bounds) -> bool:
    left, top, right, bottom = bounds
    return bool(_set_window_pos(hwnd, None, left, top, right - left, bottom - top, _KEEP_WINDOW_ORDER))


def square_corners(hwnd: int, snapped: bool) -> None:
    # Windows 11 applies this preference. Older versions ignore the attribute.
    preference = c_int(1 if snapped else 0)  # DWMWCP_DONOTROUND or DWMWCP_DEFAULT
    _set_dwm_attribute(hwnd, 33, byref(preference), sizeof(preference))
