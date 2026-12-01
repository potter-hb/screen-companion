"""Entry point: python -m screen_ask [--selftest]."""
from __future__ import annotations

import sys


def main() -> int:
    if "--selftest" in sys.argv:
        from .selftest import run
        return run()

    from PySide6.QtWidgets import QApplication
    from .app import ScreenAskApp
    from .config import Config

    app = QApplication(sys.argv)
    app.setApplicationName("ScreenCompanion")
    app.setQuitOnLastWindowClosed(False)
    cfg = Config.load()
    cfg.save()
    instance = ScreenAskApp(cfg)
    instance.start()
    if "--smoke" in sys.argv:
        from PySide6.QtCore import QTimer
        from . import capture
        from .config import PROJECT_ROOT
        from .qtutil import pil_to_pixmap

        region = capture.grab_full().crop((0, 0, 640, 360))
        instance.panel.set_preview(pil_to_pixmap(region))
        instance.panel.set_answer(
            "## 示例回答\n\n这是 **ScreenAsk** 的悬浮回答面板。\n\n"
            "- 半透明背景，文字清晰\n- 置顶悬浮，可拖动\n- 支持追问与复制\n\n"
            "`Ctrl+Alt+A` 框选屏幕任意区域提问。"
        )
        instance.panel.set_status("自检截图模式")

        def snap():
            capture.grab_full().save(str(PROJECT_ROOT / "smoke.png"))
            app.quit()

        QTimer.singleShot(1800, snap)
    if "--smoke-snip" in sys.argv:
        from PySide6.QtCore import QTimer
        from . import capture
        from .config import PROJECT_ROOT

        instance.do_snip()

        def snap_snip():
            capture.grab_full().save(str(PROJECT_ROOT / "smoke_snip.png"))
            app.quit()

        QTimer.singleShot(1500, snap_snip)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
