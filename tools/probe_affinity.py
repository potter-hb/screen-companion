"""Standalone check: create a real Win32 window and verify display affinity.

Uses only the standard library, so it runs before PySide6 is installed.
"""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from screen_ask import winproc  # noqa: E402

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
user32.DefWindowProcW.argtypes = [
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
]
user32.DefWindowProcW.restype = ctypes.c_long
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.CreateWindowExW.restype = wintypes.HWND
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.restype = wintypes.BOOL

WNDPROC = ctypes.WINFUNCTYPE(
    ctypes.c_long, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


def main() -> int:
    hinst = kernel32.GetModuleHandleW(None)
    cls = WNDCLASSW()
    cls.hInstance = hinst
    cls.lpszClassName = "CodexAffinityProbe"
    cls.lpfnWndProc = WNDPROC(lambda *a: user32.DefWindowProcW(*a))
    if not user32.RegisterClassW(ctypes.byref(cls)):
        print("RegisterClass failed", ctypes.GetLastError())
        return 1

    hwnd = user32.CreateWindowExW(
        0, cls.lpszClassName, "affinity-probe", 0,
        0, 0, 100, 100, None, None, hinst, None,
    )
    if not hwnd:
        print("CreateWindow failed", ctypes.GetLastError())
        return 1

    before = winproc.is_protected(hwnd)
    ok_on = winproc.protect_window(hwnd, True)
    after_on = winproc.is_protected(hwnd)
    ok_off = winproc.protect_window(hwnd, False)
    after_off = winproc.is_protected(hwnd)
    print(f"before={before} set_on={ok_on} protected={after_on} "
          f"set_off={ok_off} cleared={not after_off}")
    user32.DestroyWindow(hwnd)
    return 0 if (ok_on and after_on and ok_off and not after_off) else 2


if __name__ == "__main__":
    sys.exit(main())
