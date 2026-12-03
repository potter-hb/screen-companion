"""Owner-only GUI for minting activation codes. No command line needed.

Run from source:  .venv\\Scripts\\pythonw.exe tools\\license_gui.py
Or build a standalone issuer:  python tools/build_issuer.py
(keep license_private.pem next to the issuer exe; it is never bundled inside)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import (
    QApplication, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from tools.make_license import default_key_path, mint


class Issuer(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ScreenCompanion 发码器（作者专用）")
        self.setMinimumSize(560, 420)
        layout = QVBoxLayout(self)

        key = default_key_path()
        head = QLabel(f"私钥：{key}" + ("" if key.exists() else "（不存在！先运行 --init）"))
        head.setWordWrap(True)
        head.setStyleSheet("color:#8b95a5;font-size:12px;")
        layout.addWidget(head)

        box = QGroupBox("新激活码")
        form = QFormLayout(box)
        self.name = QLineEdit("朋友")
        self.days = QSpinBox()
        self.days.setRange(1, 3650)
        self.days.setValue(30)
        self.machine = QLineEdit()
        self.machine.setPlaceholderText("留空 = 不绑定机器；填指纹 = 一机一码")
        form.addRow("名字", self.name)
        form.addRow("有效天数", self.days)
        form.addRow("机器指纹", self.machine)
        layout.addWidget(box)

        row = QHBoxLayout()
        btn_fp = QPushButton("本机指纹")
        btn_fp.clicked.connect(self._fingerprint)
        btn_gen = QPushButton("生成激活码")
        btn_gen.clicked.connect(self._generate)
        btn_copy = QPushButton("复制")
        btn_copy.clicked.connect(self._copy)
        row.addWidget(btn_fp)
        row.addStretch(1)
        row.addWidget(btn_gen)
        row.addWidget(btn_copy)
        layout.addLayout(row)

        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setPlaceholderText("生成的激活码会显示在这里")
        layout.addWidget(self.out, 1)

    def _fingerprint(self):
        from screen_ask import machine

        self.machine.setText(machine.fingerprint())

    def _generate(self):
        try:
            code = mint(self.name.text().strip() or "friend",
                        self.days.value(), self.machine.text())
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "生成失败", str(exc))
            return
        self.out.setPlainText(code)

    def _copy(self):
        text = self.out.toPlainText().strip()
        if text:
            QApplication.clipboard().setText(text)


def main() -> int:
    app = QApplication(sys.argv)
    w = Issuer()
    w.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
