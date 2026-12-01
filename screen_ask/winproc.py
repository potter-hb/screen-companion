"""Win32 window protection helpers (anti-capture via display affinity)."""
from __future__ import annotations

import ctypes

_user32 = ctypes.windll.user32
_user32.SetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, ctypes.c_uint]
_user32.SetWindowDisplayAffinity.restype = ctypes.c_int
_user32.GetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint)]
_user32.GetWindowDisplayAffinity.restype = ctypes.c_int

WDA_NONE = 0x00000000
WDA_MONITORREFRESH = 0x00000001  # Windows 10 2004+: blank in captures
WDA_EXCLUDEFROMCAPTURE = 0x00000011  # Windows 10 2004+: fully excluded

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000

_user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
_user32.GetWindowLongPtrW.restype = ctypes.c_longlong
_user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_longlong]
_user32.SetWindowLongPtrW.restype = ctypes.c_longlong
_user32.SetWindowPos.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, ctypes.c_uint,
]
_user32.SetWindowPos.restype = ctypes.c_int


def protect_window(hwnd: int, enable: bool = True) -> bool:
    """Hide a window from screen capture. Returns True on success."""
    if not hwnd:
        return False
    try:
        affinity = WDA_EXCLUDEFROMCAPTURE if enable else WDA_NONE
        return bool(_user32.SetWindowDisplayAffinity(hwnd, affinity))
    except Exception:
        return False


def is_protected(hwnd: int) -> bool:
    """Return True if the window currently has a non-default display affinity."""
    if not hwnd:
        return False
    try:
        raw = _affinity_raw(hwnd)
        return raw is not None and raw != WDA_NONE
    except Exception:
        return False


def _affinity_raw(hwnd: int) -> int | None:
    """Return the raw affinity value, or None if it cannot be read."""
    affinity = ctypes.c_uint(0)
    if not _user32.GetWindowDisplayAffinity(hwnd, ctypes.byref(affinity)):
        return None
    return affinity.value


def set_click_through(hwnd: int, enable: bool = True) -> bool:
    """Let mouse events pass through the window to whatever is underneath."""
    if not hwnd:
        return False
    try:
        style = _user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        if enable:
            style |= WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE
        else:
            style &= ~(WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
        _user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style)
        # Windows caches the hit-test region; a no-op move forces a refresh.
        _user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
        return True
    except Exception:
        return False


def is_click_through(hwnd: int) -> bool:
    if not hwnd:
        return False
    try:
        return bool(_user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & WS_EX_TRANSPARENT)
    except Exception:
        return False
