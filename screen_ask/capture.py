"""Screen capture helpers: region, full virtual screen, and the active window."""
from __future__ import annotations

import base64
import ctypes
import io
import os
from ctypes import wintypes

import mss
from PIL import Image

_user32 = ctypes.windll.user32
_dwmapi = ctypes.windll.dwmapi


def _grab(region: dict) -> Image.Image:
    with mss.mss() as sct:
        shot = sct.grab(region)
        return Image.frombytes("RGB", shot.size, shot.rgb)


def virtual_screen() -> dict:
    u = _user32
    return {
        "left": u.GetSystemMetrics(76),
        "top": u.GetSystemMetrics(77),
        "width": u.GetSystemMetrics(78),
        "height": u.GetSystemMetrics(79),
    }


def grab_full() -> Image.Image:
    return _grab(virtual_screen())


def grab_region(x: int, y: int, w: int, h: int) -> Image.Image:
    return _grab({"left": x, "top": y, "width": max(1, w), "height": max(1, h)})


def foreground_hwnd() -> int:
    return _user32.GetForegroundWindow()


def window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def is_own_window(hwnd: int) -> bool:
    return window_pid(hwnd) == os.getpid()


def foreground_rect() -> tuple[int, int, int, int] | None:
    """Return (x, y, w, h) of the foreground window using DWM frame bounds."""
    hwnd = foreground_hwnd()
    if not hwnd or is_own_window(hwnd):
        return None
    rect = wintypes.RECT()
    hr = _dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect))
    if hr != 0:
        if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None
    w = rect.right - rect.left
    h = rect.bottom - rect.top
    if w <= 0 or h <= 0:
        return None
    return rect.left, rect.top, w, h


def grab_active_window() -> Image.Image | None:
    r = foreground_rect()
    if not r:
        return None
    return grab_region(*r)


def to_data_url(img: Image.Image, max_side: int = 1600) -> str:
    im = img.convert("RGB")
    if max(im.size) > max_side:
        scale = max_side / max(im.size)
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def average_hash(img: Image.Image) -> int:
    small = img.convert("L").resize((8, 8))
    pixels = list(small.getdata())
    mean = sum(pixels) / len(pixels)
    bits = 0
    for p in pixels:
        bits = (bits << 1) | (1 if p >= mean else 0)
    return bits


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")
