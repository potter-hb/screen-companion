"""End-to-end: the real AnswerPanel must honour capture protection."""
from __future__ import annotations

import ctypes
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

from screen_ask import winproc  # noqa: E402
from screen_ask.ui.overlay import AnswerPanel  # noqa: E402


def affinity(hwnd: int) -> int:
    val = ctypes.c_uint(0)
    ctypes.windll.user32.GetWindowDisplayAffinity(hwnd, ctypes.byref(val))
    return val.value


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    panel = AnswerPanel(0.9)
    results = []

    # Protection requested before the window is shown; winId() creates the HWND.
    results.append(("set_before_show", panel.set_capture_protection(True)))
    hwnd = int(panel.winId())
    results.append(("affinity_after_set", winproc.is_protected(hwnd)))

    panel.show()
    app.processEvents()
    results.append(("affinity_after_show", winproc.is_protected(hwnd)))
    results.append(("raw_affinity", hex(affinity(hwnd))))

    panel.set_capture_protection(False)
    app.processEvents()
    results.append(("affinity_after_clear", not winproc.is_protected(hwnd)))

    panel.set_capture_protection(True)
    app.processEvents()
    results.append(("affinity_after_reenable", winproc.is_protected(hwnd)))

    for name, value in results:
        print(f"{name}={value}")
    ok = all(v for _, v in results if isinstance(v, bool)) and affinity(hwnd) == winproc.WDA_EXCLUDEFROMCAPTURE
    print("ALL OK" if ok else "FAILED")
    panel.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
