"""Owner-only GUI for minting activation codes. No command line needed.

Run from source:  .venv\\Scripts\\pythonw.exe tools\\license_gui.py
Or build a standalone issuer:  python tools/build_issuer.py
(keep license_private.pem next to the issuer exe; it is never bundled inside)
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QFormLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
    QSpinBox, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from tools.make_license import default_key_path, load_history, mint


class Issuer(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ScreenCompanion 发码器（作者专用）")
        self.setMinimumSize(560, 420)
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs, 1)
        page = QWidget()
        layout = QVBoxLayout(page)
        tabs.addTab(page, "发码")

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

        # --- history tab ---
        hist = QWidget()
        hv = QVBoxLayout(hist)
        self.hist_table = QTableWidget(0, 5)
        self.hist_table.setHorizontalHeaderLabels(["时间", "名字", "到期", "机器", "状态"])
        self.hist_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.hist_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.hist_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.hist_table.itemDoubleClicked.connect(lambda _: self._copy_hist())
        hv.addWidget(self.hist_table, 1)
        hrow = QHBoxLayout()
        btn_refresh = QPushButton("刷新")
        btn_refresh.clicked.connect(self._load_history)
        btn_copyhist = QPushButton("复制选中码")
        btn_copyhist.clicked.connect(self._copy_hist)
        hrow.addStretch(1)
        hrow.addWidget(btn_refresh)
        hrow.addWidget(btn_copyhist)
        hv.addLayout(hrow)
        hint = QLabel("双击行或点「复制选中码」即可取回该历史激活码。")
        hint.setStyleSheet("color:#8b95a5;font-size:11px;")
        hv.addWidget(hint)
        tabs.addTab(hist, "历史码")
        self._load_history()

    def _load_history(self):
        import datetime

        rows = load_history()
        self.hist_table.setRowCount(len(rows))
        today = datetime.date.today().isoformat()
        for i, r in enumerate(rows):
            vals = [r.get("time", ""), r.get("name", ""), r.get("exp", ""),
                    r.get("machine") or "不绑定",
                    "有效" if r.get("exp", "") >= today else "过期"]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(v)
                if c == 0:
                    item.setData(Qt.UserRole, r.get("code", ""))
                self.hist_table.setItem(i, c, item)

    def _copy_hist(self):
        row = self.hist_table.currentRow()
        if row < 0:
            return
        item = self.hist_table.item(row, 0)
        code = item.data(Qt.UserRole) if item else ""
        if code:
            QApplication.clipboard().setText(code)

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
        self._load_history()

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
