"""Acceptance test: is the real AnswerPanel visible to different capture paths?

Runs the panel with protection ON, screenshots it via mss (GDI) and PrintWindow,
then repeats with protection OFF as a control. Reports whether the panel's
pixels are present in each capture.
"""
from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import mss  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from screen_ask import winproc  # noqa: E402
from screen_ask.ui.overlay import AnswerPanel  # noqa: E402

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
user32.GetWindowDC.argtypes = [wintypes.HWND]
user32.GetWindowDC.restype = wintypes.HDC
user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
user32.PrintWindow.restype = wintypes.BOOL
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]

PW_RENDERFULLCONTENT = 0x00000002
_BACKGROUND = None
_BACKGROUND_FULL = None


def _workstation_locked() -> bool:
    """OpenInputDesktop fails while the workstation is locked."""
    import ctypes
    u = ctypes.windll.user32
    u.OpenInputDesktop.restype = ctypes.c_void_p
    h = u.OpenInputDesktop(0, False, 0x0001)  # DESKTOP_READOBJECTS
    if not h:
        return True
    u.CloseDesktop(ctypes.c_void_p(h))
    return False


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.GetDIBits.argtypes = [
    wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
    wintypes.LPVOID, ctypes.POINTER(BITMAPINFO), wintypes.UINT,
]
gdi32.GetDIBits.restype = ctypes.c_int


def panel_rect(panel: AnswerPanel) -> tuple[int, int, int, int]:
    hwnd = int(panel.winId())
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top


def grab_mss(x: int, y: int, w: int, h: int) -> Image.Image:
    with mss.mss() as sct:
        shot = sct.grab({"left": x, "top": y, "width": w, "height": h})
    return Image.frombytes("RGB", shot.size, shot.rgb)


def grab_full() -> Image.Image:
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])
    return Image.frombytes("RGB", shot.size, shot.rgb)


def grab_printwindow(hwnd: int, w: int, h: int) -> Image.Image:
    hdc = user32.GetWindowDC(hwnd)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    ok = user32.PrintWindow(hwnd, mdc, PW_RENDERFULLCONTENT)
    bmi = BITMAPINFO()
    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.bmiHeader.biWidth = w
    bmi.bmiHeader.biHeight = -h
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(hwnd, hdc)
    if not ok:
        print("  PrintWindow returned 0")
    return img


def panel_pixels_present(captured: Image.Image, x: int, y: int, w: int, h: int) -> bool:
    """Compare the capture against the desktop behind the panel.

    A large mean difference means the panel's pixels reached the capture; a
    near-zero difference means the capture only saw the background.
    """
    diff = ImageChops.difference(captured.convert("L"), _BACKGROUND.convert("L"))
    mean_diff = sum(diff.getdata()) / (diff.width * diff.height)
    print(f"  mean abs diff vs background = {mean_diff:.2f}")
    return mean_diff > 12.0


def run_case(app, protected: bool) -> dict:
    global _BACKGROUND, _BACKGROUND_FULL
    panel = AnswerPanel(0.9)
    panel.set_capture_protection(protected)
    panel.set_answer("## 测试面板\n\n这是用于验证防捕获功能的示例内容。")
    panel.show()
    panel.raise_()
    for _ in range(8):
        app.processEvents()
        panel.force_top()
    for _ in range(30):
        app.processEvents()
        time.sleep(0.03)
    app.processEvents()
    x, y, w, h = panel_rect(panel)
    # Capture the background with the panel hidden immediately before the
    # protected capture, so a changing desktop (clock, other windows) does not
    # produce a false difference.
    panel.hide()
    for _ in range(10):
        app.processEvents()
    _BACKGROUND = grab_mss(x, y, w, h)
    panel.show()
    panel.raise_()
    for _ in range(20):
        app.processEvents()
        panel.force_top()
    app.processEvents()
    hwnd = int(panel.winId())
    print(f"[protection={'ON' if protected else 'OFF'}] hwnd={hwnd} "
          f"affinity=0x{winproc._affinity_raw(hwnd):x} rect=({x},{y},{w}x{h})")

    via_mss = grab_mss(x, y, w, h)
    via_print = grab_printwindow(hwnd, w, h)
    tag = "on" if protected else "off"
    via_mss.save(Path(__file__).parent / f"accept_{tag}_mss.png")
    via_print.save(Path(__file__).parent / f"accept_{tag}_printwindow.png")
    seen_mss = panel_pixels_present(via_mss, x, y, w, h)
    seen_print = panel_pixels_present(via_print, x, y, w, h)
    panel.close()
    app.processEvents()
    return {"mss": seen_mss, "printwindow": seen_print}


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    if _workstation_locked():
        print("SKIP: workstation locked; screen-capture comparison unreliable")
        return 0
    on = run_case(app, True)
    off = run_case(app, False)

    print()
    print(f"{'capture path':<14}{'protection ON':>16}{'protection OFF':>17}   verdict")
    expectations = {
        # GDI desktop capture is what OBS / screenshot tools / most screen
        # shares use; display affinity must block it.
        "mss": "BLOCKED",
        # PrintWindow asks the window to paint itself, so DWM composes it
        # regardless of affinity. Expected to see the panel either way.
        "printwindow": "NOT BLOCKED",
    }
    for path, expected in expectations.items():
        a, b = on[path], off[path]
        actual = "BLOCKED" if (not a and b) else ("NOT BLOCKED" if a else "inconclusive")
        mark = "OK" if actual == expected else "UNEXPECTED"
        print(f"{path:<14}{str(a):>16}{str(b):>17}   {actual}  [{mark}]")
    ok = (not on["mss"] and off["mss"]) and on["printwindow"]
    print()
    print("ACCEPTANCE PASS" if ok else "ACCEPTANCE FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
