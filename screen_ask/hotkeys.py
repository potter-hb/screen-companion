"""Global hotkeys: keyboard via RegisterHotKey, mouse buttons via WH_MOUSE_LL.

RegisterHotKey cannot bind mouse buttons, so side buttons (XBUTTON1/2) need a
low-level mouse hook. Both paths feed the same callback table.
"""
from __future__ import annotations

import ctypes
import threading
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Qt, Signal, Slot
from PySide6.QtWidgets import QApplication, QWidget

_user32 = ctypes.windll.user32
WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 1, 2, 4, 8

WH_MOUSE_LL = 14
WM_XBUTTONDOWN = 0x020B
WM_XBUTTONUP = 0x020C
XBUTTON1, XBUTTON2 = 1, 2

MOUSE_ALIASES = {
    "mouse4": XBUTTON1, "mouse5": XBUTTON2,
    "xbutton1": XBUTTON1, "xbutton2": XBUTTON2,
    "侧键1": XBUTTON1, "侧键2": XBUTTON2, "鼠标侧键": XBUTTON1,
    "middle": 3, "mouse3": 3,
}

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


class _MouseHook(QObject):
    """Low-level mouse hook delivering side-button presses on the Qt thread."""

    pressed = Signal(int)

    def __init__(self):
        super().__init__()
        self._handle = None
        self._callback = None
        self._proc = None
        self._down: set[int] = set()
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()

    def start(self) -> bool:
        if self._handle:
            return True
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self._ready.wait(timeout=3.0)

    def _run(self):
        proc = self._proc = _HOOK(self._on_hook)
        self._handle = _user32.SetWindowsHookExW(WH_MOUSE_LL, proc, None, 0)
        self._ready.set()
        if not self._handle:
            return
        msg = wintypes.MSG()
        _user32.GetMessageW(ctypes.byref(msg), None, 0, 0)

    def _on_hook(self, n_code, w_param, l_param):
        if n_code >= 0:
            msg = wintypes.MSG.from_address(l_param)
            if msg.message == WM_XBUTTONDOWN:
                button = (msg.wParam >> 16) & 0xFFFF
                if button in (XBUTTON1, XBUTTON2) and button not in self._down:
                    self._down.add(button)
                    self.pressed.emit(button)
            elif msg.message == WM_XBUTTONUP:
                self._down.discard((msg.wParam >> 16) & 0xFFFF)
        return _user32.CallNextHookEx(self._handle, n_code, w_param, l_param)

    def stop(self):
        if self._handle:
            _user32.UnhookWindowsHookEx(self._handle)
            self._handle = None
        if self._thread and self._thread.is_alive():
            _user32.PostThreadMessageW(self._thread.ident, 0x0012, 0, 0)  # WM_QUIT


_HOOK = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
_user32.SetWindowsHookExW.argtypes = [
    ctypes.c_int, _HOOK, wintypes.HINSTANCE, wintypes.DWORD
]
_user32.SetWindowsHookExW.restype = wintypes.HANDLE
_user32.CallNextHookEx.argtypes = [
    wintypes.HANDLE, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM
]
_user32.CallNextHookEx.restype = ctypes.c_long
_user32.UnhookWindowsHookEx.argtypes = [wintypes.HANDLE]
_user32.UnhookWindowsHookEx.restype = wintypes.BOOL
_user32.GetMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT
]
_user32.GetMessageW.restype = wintypes.BOOL
_user32.PostThreadMessageW.argtypes = [
    wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
]
_user32.PostThreadMessageW.restype = wintypes.BOOL
_user32.RegisterHotKey.argtypes = [
    wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT
]
_user32.RegisterHotKey.restype = wintypes.BOOL
_user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.UnregisterHotKey.restype = wintypes.BOOL


def parse_hotkey(text: str) -> tuple[int, int] | None:
    """Parse "ctrl+alt+a" -> (mods, vk). Mouse buttons encode a negative VK."""
    mods = 0
    vk = None
    for part in text.lower().replace(" ", "").split("+"):
        if not part:
            continue
        if part in _MODS:
            mods |= _MODS[part]
        elif part in MOUSE_ALIASES:
            vk = -MOUSE_ALIASES[part]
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


def describe(parsed: tuple[int, int]) -> str:
    """Inverse of parse_hotkey: (3, 65) -> "ctrl+alt+a"."""
    mods, vk = parsed
    names = []
    for flag, label in ((MOD_WIN, "win"), (MOD_CONTROL, "ctrl"), (MOD_ALT, "alt"), (MOD_SHIFT, "shift")):
        if mods & flag:
            names.append(label)
    if vk < 0:
        names.append({XBUTTON1: "mouse4", XBUTTON2: "mouse5", 3: "middle"}[-vk])
    else:
        names.append(_vk_name(vk))
    return "+".join(names)


def _vk_name(vk: int) -> str:
    for name, code in _VK.items():
        if code == vk:
            return name
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk).lower()
    return f"vk{vk:02x}"


def is_mouse_binding(parsed: tuple[int, int]) -> bool:
    return parsed[1] < 0


class _MouseDispatcher(QObject):
    """Runs the callback on the Qt thread; HotkeyManager is not a QObject."""

    def __init__(self, callbacks: dict[int, object]):
        super().__init__()
        self._callbacks = callbacks

    @Slot(int)
    def dispatch(self, button: int):
        cb = self._callbacks.get(button)
        if cb:
            cb()


class HotkeyManager(QAbstractNativeEventFilter):
    def __init__(self):
        super().__init__()
        self._callbacks: dict[int, object] = {}
        self._mouse_callbacks: dict[int, object] = {}
        self._bindings: dict[str, str] = {}
        self._next_id = 1
        self._win = QWidget()
        self._hwnd = int(self._win.winId())
        self._mouse = _MouseHook()
        self._dispatcher = _MouseDispatcher(self._mouse_callbacks)
        # The hook emits from its own thread; force delivery on the Qt thread.
        self._mouse.pressed.connect(
            self._dispatcher.dispatch, Qt.QueuedConnection,
        )
        QApplication.instance().installNativeEventFilter(self)

    def register(self, hotkey: str, callback, name: str = "") -> bool:
        parsed = parse_hotkey(hotkey)
        if not parsed:
            return False
        if name:
            self._bindings[name] = hotkey
        mods, vk = parsed
        if vk < 0:
            if not self._mouse.start():
                return False
            self._mouse_callbacks[-vk] = callback
            return True
        hid = self._next_id
        if not _user32.RegisterHotKey(self._hwnd, hid, mods, vk):
            return False
        self._callbacks[hid] = callback
        self._next_id += 1
        return True

    def _fire_mouse(self, button: int):
        cb = self._mouse_callbacks.get(button)
        if cb:
            cb()

    def unregister_all(self) -> None:
        for hid in list(self._callbacks):
            _user32.UnregisterHotKey(self._hwnd, hid)
        self._callbacks.clear()
        self._mouse_callbacks.clear()
        self._bindings.clear()
        self._mouse.stop()

    def conflicts(self) -> list[str]:
        """Report bindings that collide with another binding's key combo."""
        seen: dict[tuple[int, int], str] = {}
        clashes = []
        for name, combo in self._bindings.items():
            parsed = parse_hotkey(combo)
            if not parsed:
                continue
            if parsed in seen:
                clashes.append(f"{name} 与 {seen[parsed]} 都是 {describe(parsed)}")
            else:
                seen[parsed] = name
        return clashes

    def nativeEventFilter(self, eventType, message):
        if eventType == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY:
                cb = self._callbacks.get(int(msg.wParam))
                if cb:
                    cb()
                return True, 0
        return False, 0
