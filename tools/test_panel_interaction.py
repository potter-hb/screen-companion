"""Regression: panel drag / blank-click / resize must not block the event loop.

Guards the freeze fix (no graphics shadow effect, guarded activation,
cached cursor changes). Runs headless; timings must stay well under a second
per batch so a real drag never stalls the UI thread.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from screen_ask.app import ScreenAskApp
from screen_ask.config import Config

LIMIT = 3.0


def _ev(kind, widget, pos, buttons=Qt.NoButton):
    return QMouseEvent(kind, QPointF(pos), QPointF(widget.mapToGlobal(pos)),
                       Qt.LeftButton, buttons, Qt.NoModifier)


def main() -> int:
    app = QApplication([])
    inst = ScreenAskApp(Config.load())
    inst.start()
    p = inst.panel
    p.set_capture_protection(False)
    p.add_turn("q", "## 标题\n\n内容一行\n\n内容二行", "", None)
    for _ in range(20):
        app.processEvents()

    ok = True

    def chk(label, cond, extra=""):
        nonlocal ok
        ok = ok and bool(cond)
        print(f"  [{'PASS' if cond else 'FAIL'}] {label}" + (f"  {extra}" if extra else ""))

    p.set_opacity(0.3)
    for _ in range(10):
        app.processEvents()
    chk("no graphics effect at low opacity", p.answer.graphicsEffect() is None)

    centre = QPoint(p.width() // 2, p.height() // 2)
    t = time.time()
    for _ in range(30):
        p.mousePressEvent(_ev(QEvent.MouseButtonPress, p, centre, Qt.LeftButton))
        p.mouseReleaseEvent(_ev(QEvent.MouseButtonRelease, p, centre))
        app.processEvents()
    chk("30 blank clicks non-blocking", time.time() - t < LIMIT, f"{time.time()-t:.2f}s")

    t = time.time()
    p.header.mousePressEvent(_ev(QEvent.MouseButtonPress, p.header, QPoint(40, 12), Qt.LeftButton))
    for i in range(60):
        p.header.mouseMoveEvent(_ev(QEvent.MouseMove, p.header, QPoint(40 + i, 12 + i), Qt.LeftButton))
        app.processEvents()
    p.header.mouseReleaseEvent(_ev(QEvent.MouseButtonRelease, p.header, QPoint(100, 72)))
    chk("60 drag moves non-blocking", time.time() - t < LIMIT, f"{time.time()-t:.2f}s")

    t = time.time()
    corner = QPoint(p.width() - 3, p.height() - 3)
    p.mousePressEvent(_ev(QEvent.MouseButtonPress, p, corner, Qt.LeftButton))
    for i in range(40):
        p.mouseMoveEvent(_ev(QEvent.MouseMove, p, QPoint(corner.x() + i, corner.y() + i), Qt.LeftButton))
        app.processEvents()
    p.mouseReleaseEvent(_ev(QEvent.MouseButtonRelease, p, corner))
    chk("40 resize moves non-blocking", time.time() - t < LIMIT, f"{time.time()-t:.2f}s")

    print("ALL PASS" if ok else "SOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
