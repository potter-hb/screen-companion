"""Dialog listing saved Q&A history; double-click a row to reload it."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout,
)

from .. import history


class HistoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.chosen: dict | None = None
        self.setWindowTitle("问答历史")
        self.setMinimumSize(560, 480)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        layout = QVBoxLayout(self)
        note = QLabel(f"保存在：{history.HISTORY_PATH}")
        note.setStyleSheet("color:#888;")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.list = QListWidget()
        records = history.load()
        for rec in reversed(records):
            q = (rec.get("question") or "").replace("\n", " ")
            label = f"[{rec.get('time', '')}] {q[:60]}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, rec)
            self.list.addItem(item)
        if not records:
            self.list.addItem(QListWidgetItem("（暂无记录）"))
        self.list.itemDoubleClicked.connect(self._pick)
        layout.addWidget(self.list, 1)
        close = QPushButton("关闭")
        close.clicked.connect(self.reject)
        layout.addWidget(close)

    def _pick(self, item: QListWidgetItem):
        rec = item.data(Qt.UserRole)
        if rec:
            self.chosen = rec
            self.accept()
