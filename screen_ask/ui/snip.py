"""Fullscreen region-selection overlay (frozen-screen snip, ShareX/Snipaste style)."""
from __future__ import annotations

from PySide6.QtCore import Qt, QPoint, QRect, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget


class SnipOverlay(QWidget):
    region_selected = Signal(int, int, int, int)
    cancelled = Signal()

    def __init__(self, frozen: QPixmap, virtual_geo: QRect):
        super().__init__()
        self._pix = frozen
        self._start: QPoint | None = None
        self._end: QPoint | None = None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setGeometry(virtual_geo)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)

    def _selection(self) -> QRect | None:
        if self._start is None or self._end is None:
            return None
        return QRect(self._start, self._end).normalized()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.drawPixmap(0, 0, self._pix)
        p.fillRect(self.rect(), QColor(0, 0, 0, 110))
        sel = self._selection()
        if sel and sel.width() > 1 and sel.height() > 1:
            p.drawPixmap(sel, self._pix, sel)
            pen = QPen(QColor(127, 178, 255), 2)
            p.setPen(pen)
            p.drawRect(sel)
            label = f"{sel.width()} x {sel.height()}"
            p.setPen(QColor(255, 255, 255))
            p.drawText(sel.topLeft() + QPoint(6, -6), label)
        p.setPen(QColor(255, 255, 255, 220))
        f = p.font()
        f.setPointSize(12)
        p.setFont(f)
        p.drawText(
            self.rect().adjusted(0, 18, 0, 0),
            Qt.AlignHCenter | Qt.AlignTop,
            "拖动框选要提问的区域 · Esc 取消",
        )

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._start = ev.position().toPoint()
            self._end = self._start
            self.update()

    def mouseMoveEvent(self, ev):
        if self._start is not None:
            self._end = ev.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.LeftButton or self._start is None:
            return
        self._end = ev.position().toPoint()
        sel = self._selection()
        self.close()
        if sel and sel.width() > 3 and sel.height() > 3:
            self.region_selected.emit(sel.x(), sel.y(), sel.width(), sel.height())
        else:
            self.cancelled.emit()

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            self.close()
            self.cancelled.emit()
