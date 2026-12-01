"""Global hotkeys via Win32 RegisterHotKey plus a Qt native event filter."""
from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter
from PySide6.QtWidgets import QApplication, QWidget

_user32 = ctypes.windll.user32
WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 1, 2, 4, 8

_MODS = {
    "ctrl": MOD_CONTROL, "control": MOD_CONTROL, "alt": MOD_ALT,
    "shift": MOD_SHIFT, "win": MOD_WIN, "meta": MOD_WIN,
}

_VK = {
    "space": 0x20, "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B,
    "escape": 0x1B, "backspace": 0x08, "insert": 0x2D, "delete": 0x2E,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
}
for _i in range(1, 13):
    _VK[f"f{_i}"] = 0x6F + _i


def parse_hotkey(text: str) -> tuple[int, int] | None:
    mods = 0
    vk = None
    for part in text.lower().replace(" ", "").split("+"):
        if not part:
            continue
        if part in _MODS:
            mods |= _MODS[part]
        elif len(part) == 1 and part.isalpha():
            vk = ord(part.upper())
        elif len(part) == 1 and part.isdigit():
            vk = ord(part)
        elif part in _VK:
            vk = _VK[part]
        else:
            return None
    if vk is None:
        return None
    return mods, vk


class HotkeyManager(QAbstractNativeEventFilter):
    def __init__(self):
        super().__init__()
        self._callbacks: dict[int, object] = {}
        self._next_id = 1
        self._win = QWidget()
        self._hwnd = int(self._win.winId())
        QApplication.instance().installNativeEventFilter(self)

    def register(self, hotkey: str, callback) -> bool:
        parsed = parse_hotkey(hotkey)
        if not parsed:
            return False
        mods, vk = parsed
        hid = self._next_id
        if not _user32.RegisterHotKey(self._hwnd, hid, mods, vk):
            return False
        self._callbacks[hid] = callback
        self._next_id += 1
        return True

    def unregister_all(self) -> None:
        for hid in list(self._callbacks):
            _user32.UnregisterHotKey(self._hwnd, hid)
        self._callbacks.clear()

    def nativeEventFilter(self, eventType, message):
        if eventType == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY:
                cb = self._callbacks.get(int(msg.wParam))
                if cb:
                    cb()
                return True, 0
        return False, 0
