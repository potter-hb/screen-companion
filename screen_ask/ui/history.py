"""Session browser: pick a past session and restore its turns."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

from .. import history


class SessionDialog(QDialog):
    """Left: sessions. Right: preview of the selected one."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.chosen: list[dict] | None = None
        self.setWindowTitle("会话记录")
        self.setMinimumSize(820, 560)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)

        layout = QVBoxLayout(self)
        note = QLabel(f"保存在：{history.HISTORY_PATH}")
        note.setStyleSheet("color:#888;font-size:11px;")
        note.setWordWrap(True)
        layout.addWidget(note)

        split = QSplitter(Qt.Horizontal)
        self.list = QListWidget()
        self.list.setFixedWidth(300)
        split.addWidget(self.list)

        self.preview = QTextBrowser()
        self.preview.setReadOnly(True)
        self.preview.setStyleSheet("QTextBrowser{color:#dfe3ea;font-size:13px;}")
        split.addWidget(self.preview)
        layout.addWidget(split, 1)

        row = QHBoxLayout()
        row.addStretch(1)
        btn_rename = QPushButton("重命名")
        btn_rename.clicked.connect(self._rename)
        btn_open = QPushButton("打开会话")
        btn_open.clicked.connect(self._open)
        btn_close = QPushButton("关闭")
        btn_close.clicked.connect(self.reject)
        row.addWidget(btn_rename)
        row.addWidget(btn_open)
        row.addWidget(btn_close)
        layout.addLayout(row)

        self._sessions = history.sessions()
        last_day = None
        for s in self._sessions:
            day = history.day_label(s["time"])
            if day != last_day:
                header = QListWidgetItem(f"── {day} ──")
                header.setFlags(Qt.NoItemFlags)
                header.setForeground(Qt.gray)
                self.list.addItem(header)
                last_day = day
            label = f"{s['time']}  ·  {len(s['turns'])} 轮\n{s['title']}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, s)
            thumb = s["turns"][0].get("thumb") if s["turns"] else ""
            if thumb:
                pm = QPixmap(thumb)
                if not pm.isNull():
                    item.setIcon(_icon_scaled(pm, 40, 26))
            self.list.addItem(item)
        if not self._sessions:
            self.list.addItem(QListWidgetItem("（暂无记录）"))

        self.list.currentItemChanged.connect(self._preview)
        self.list.itemDoubleClicked.connect(lambda _: self._open())
        if self._sessions:
            self.list.setCurrentRow(0)

    def _preview(self, current, _previous=None):
        if not current:
            return
        s = current.data(Qt.UserRole)
        if not s:
            return
        parts = []
        for i, t in enumerate(s["turns"], 1):
            q = (t.get("question") or "").replace("\n", " ")
            a = (t.get("answer") or "").strip()
            parts.append(f"**第 {i} 轮 · {q[:50]}**\n\n{a[:400]}")
        self.preview.setMarkdown("\n\n---\n\n".join(parts))

    def _open(self):
        item = self.list.currentItem()
        if not item:
            return
        s = item.data(Qt.UserRole)
        if s:
            self.chosen = s["turns"]
            self.accept()

    def _rename(self):
        item = self.list.currentItem()
        if not item:
            return
        s = item.data(Qt.UserRole)
        if not s:
            return
        title, ok = QInputDialog.getText(
            self, "重命名会话", "给这个会话起个名字（按任务分类）：", text=s["title"]
        )
        if ok and title.strip():
            history.rename_session(s["session"], title)
            s["title"] = title.strip()[:60]
            item.setText(f"{s['time']}  ·  {len(s['turns'])} 轮\n{s['title']}")


def _icon_scaled(pm: QPixmap, w: int, h: int):
    from PySide6.QtGui import QIcon

    return QIcon(pm.scaled(QSize(w, h), Qt.KeepAspectRatio, Qt.SmoothTransformation))
