"""Activation dialog shown when no valid license is present."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
)

from .. import license, machine


class ActivateDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("激活 ScreenCompanion")
        self.setMinimumWidth(460)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        layout = QVBoxLayout(self)

        ok, info = license.status()
        head = QLabel(
            f"已激活：{info['name']}，有效期至 {info['exp']}" if ok
            else f"当前状态：{info}"
        )
        head.setWordWrap(True)
        head.setStyleSheet("color:#8b95a5;font-size:12px;")
        layout.addWidget(head)

        tip = QLabel("输入作者提供的激活码（含有效期，离线校验）。")
        tip.setWordWrap(True)
        layout.addWidget(tip)

        fp_row = QHBoxLayout()
        fp = machine.fingerprint()
        fp_label = QLabel(f"本机指纹：{fp}")
        fp_label.setStyleSheet("color:#8b95a5;font-size:12px;")
        fp_row.addWidget(fp_label, 1)
        btn_copy = QPushButton("复制")
        btn_copy.setToolTip("把指纹发给作者，可换取绑定本机的激活码")
        btn_copy.clicked.connect(lambda: QApplication.clipboard().setText(fp))
        fp_row.addWidget(btn_copy)
        layout.addLayout(fp_row)

        note = QLabel("不绑定机器的码任何电脑都能用；绑定码只在本机生效。")
        note.setWordWrap(True)
        note.setStyleSheet("color:#8b95a5;font-size:11px;")
        layout.addWidget(note)

        self.code = QLineEdit()
        self.code.setPlaceholderText("粘贴激活码…")
        layout.addWidget(self.code)

        self.err = QLabel("")
        self.err.setWordWrap(True)
        self.err.setStyleSheet("color:#ff8a80;font-size:12px;")
        layout.addWidget(self.err)

        row = QHBoxLayout()
        row.addStretch(1)
        btn_ok = QPushButton("激活")
        btn_ok.clicked.connect(self._try)
        btn_quit = QPushButton("退出")
        btn_quit.clicked.connect(self.reject)
        row.addWidget(btn_ok)
        row.addWidget(btn_quit)
        layout.addLayout(row)

    def _try(self):
        ok, info = license.verify_code(self.code.text())
        if not ok:
            self.err.setText(str(info))
            return
        license.save_code(self.code.text())
        self.accept()
