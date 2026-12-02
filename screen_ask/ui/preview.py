"""Full-size screenshot viewer opened from the thumbnail."""
from __future__ import annotations

import io

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog, QLabel, QScrollArea, QVBoxLayout


class PreviewDialog(QDialog):
    def __init__(self, image, parent=None):
        super().__init__(parent)
        self.setWindowTitle("截图预览")
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.setMinimumSize(720, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        buf = io.BytesIO()
        image.convert("RGB").save(buf, format="PNG")
        pm = QPixmap()
        pm.loadFromData(buf.getvalue())

        self.label = QLabel()
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setPixmap(pm)

        scroll = QScrollArea()
        scroll.setWidget(self.label)
        scroll.setAlignment(Qt.AlignCenter)
        scroll.setWidgetResizable(False)
        layout.addWidget(scroll)

        self._pixmap = pm
        self._fit_to_window()

    def _fit_to_window(self) -> None:
        """Scale down once on open so the whole shot is visible; scroll for 1:1."""
        avail = self.size()
        scaled = self._pixmap.scaled(
            avail.width() - 24, avail.height() - 24,
            Qt.KeepAspectRatio, Qt.SmoothTransformation,
        )
        self.label.setPixmap(scaled)

    def keyPressEvent(self, ev):
        if ev.key() in (Qt.Key_Escape, Qt.Key_Space):
            self.accept()
            return
        super().keyPressEvent(ev)
