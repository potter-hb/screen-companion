"""Entry point: python -m screen_ask [--selftest]."""
from __future__ import annotations

import socket
import sys

_SINGLETON_PORTS = (47399, 37399, 27399)
_WAKE_MESSAGE = b"wake"
_SINGLETON: dict = {}


def _acquire_singleton() -> bool:
    """Bind a loopback port so a second copy exits instead of doubling up.

    Two instances meant two panels, both answering the same global hotkeys,
    which looked like the hide shortcut spawning a new window.

    Windows reserves port ranges (Hyper-V), so try a few candidates. A port
    that is merely taken by another copy of us is detected by connecting to
    it; a port that cannot be bound at all is skipped.
    """
    for port in _SINGLETON_PORTS:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as exc:
            sock.close()
            # 10013 = reserved by the OS; try the next candidate.
            if getattr(exc, "winerror", None) == 10013:
                continue
            # otherwise someone already listens there
            _SINGLETON["port"] = port
            return False
        sock.listen(1)
        _SINGLETON["sock"] = sock
        _SINGLETON["port"] = port
        return True
    return True  # no usable port; better to run than to refuse to start


def _wait_for_wake(callback) -> None:
    """Block in a thread until a second instance asks us to come forward."""
    import threading

    def serve():
        while True:
            sock = _SINGLETON.get("sock")
            if sock is None:
                return
            try:
                conn, _ = sock.accept()
            except OSError:
                return
            with conn:
                conn.recv(16)
            callback()

    threading.Thread(target=serve, daemon=True, name="singleton-listener").start()


def _wake_existing() -> None:
    """Ask the running instance to show its panel."""
    port = _SINGLETON.get("port", _SINGLETON_PORTS[0])
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
            s.sendall(_WAKE_MESSAGE)
    except OSError:
        pass


def main() -> int:
    if "--selftest" in sys.argv:
        from .selftest import run
        return run()
    if "--version" in sys.argv:
        from . import license
        from .config import PROJECT_ROOT
        ok, info = license.status()
        state = f"activated for {info['name']} until {info['exp']}" if ok else str(info)
        line = f"ScreenCompanion 1.0 | data={PROJECT_ROOT} | license: {state}"
        print(line)
        # a --noconsole exe has no stdout; also drop a file next to the exe
        try:
            (PROJECT_ROOT / "version_info.txt").write_text(line, encoding="utf-8")
        except OSError:
            pass
        return 0
    if "--smoke" in sys.argv:
        pass  # smoke runs may be launched by tests; allow it through
    elif not _acquire_singleton():
        _wake_existing()
        print("ScreenCompanion already running; the existing window was brought forward.")
        return 0

    from PySide6.QtWidgets import QApplication
    from .app import ScreenAskApp
    from .config import Config

    app = QApplication(sys.argv)
    app.setApplicationName("ScreenCompanion")
    app.setQuitOnLastWindowClosed(False)
    if not any(f in sys.argv for f in ("--dev", "--smoke", "--selftest")):
        from . import license
        from .ui.activate import ActivateDialog
        ok, _info = license.status()
        if not ok:
            dlg = ActivateDialog()
            if not dlg.exec():
                return 0
    cfg = Config.load()
    cfg.save()
    instance = ScreenAskApp(cfg)
    instance.start()
    if _SINGLETON.get("sock") is not None:
        # A second launch should surface this window rather than do nothing.
        _wait_for_wake(lambda: instance.panel.focus_input())
    if "--smoke" in sys.argv:
        from PySide6.QtCore import QTimer
        from . import capture
        from .config import PROJECT_ROOT
        instance.panel.set_answer(
            "## 示例回答\n\n这是 **ScreenCompanion** 的悬浮回答面板。\n\n"
            "- 半透明背景，文字清晰\n- 置顶悬浮，可拖动\n- 底部可直接输入追问\n\n"
            "`Ctrl+Alt+A` 全屏识别，`Ctrl+Alt+F` 跳到输入框。"
        )
        instance.panel.set_status("自检截图模式")

        def snap():
            capture.grab_full().save(str(PROJECT_ROOT / "smoke.png"))
            app.quit()

        QTimer.singleShot(1800, snap)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
