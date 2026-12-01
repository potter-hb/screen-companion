"""Floating, semi-transparent, always-on-top answer panel."""
from __future__ import annotations

import ctypes

from PySide6.QtCore import Qt, Signal, QPoint
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSizeGrip, QSlider, QTextBrowser, QVBoxLayout, QWidget,
)

from .. import winproc

_ICON_BTN_STYLE = (
    "QPushButton{color:#cdd6e4;background:rgba(255,255,255,0.06);"
    "border:none;border-radius:4px;font-size:14px;padding:0;}"
    "QPushButton:hover{background:rgba(255,255,255,0.20);color:#ffffff;}"
)


def _pretty(combo: str) -> str:
    """'ctrl+alt+a' -> 'Ctrl+Alt+A' for display."""
    if not combo:
        return "未绑定"
    return "+".join(p[:1].upper() + p[1:] for p in combo.split("+"))


class _Header(QFrame):
    def __init__(self, panel: "AnswerPanel"):
        super().__init__()
        self._panel = panel
        self._drag: QPoint | None = None
        self.setCursor(Qt.SizeAllCursor)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._drag = ev.globalPosition().toPoint() - self._panel.frameGeometry().topLeft()

    def mouseMoveEvent(self, ev):
        if self._drag is not None and ev.buttons() & Qt.LeftButton:
            self._panel.move(ev.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, ev):
        self._drag = None


class AnswerPanel(QWidget):
    follow_up = Signal(str)
    settings_clicked = Signal()
    hide_clicked = Signal()
    history_clicked = Signal()
    recapture_clicked = Signal()

    def __init__(self, opacity: float = 0.9, font_family: str = "", font_size: int = 13):
        super().__init__()
        self._bg_alpha = opacity
        self._placed = False
        self._capture_protection = False
        self._font_family = font_family
        self._font_size = font_size
        self._click_through = False
        self._hotkeys: dict[str, str] = {}
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMinimumSize(360, 260)
        self.resize(460, 560)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        header = _Header(self)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(4)
        title = QLabel("AI 陪伴助手")
        title.setStyleSheet("color:#f2f4f8;font-weight:600;font-size:13px;")
        hl.addWidget(title)
        hl.addStretch(1)
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(40, 100)
        self.opacity_slider.setValue(int(self._bg_alpha * 100))
        self.opacity_slider.setFixedWidth(64)
        self.opacity_slider.setToolTip("背景不透明度")
        self.opacity_slider.valueChanged.connect(self._on_opacity)
        hl.addWidget(self.opacity_slider)
        for glyph, tip, sig in (
            ("↻", "重新识别（重新截屏提问）", self.recapture_clicked),
            ("≣", "历史记录", self.history_clicked),
            ("⚙", "设置（含快捷键绑定）", self.settings_clicked),
            ("—", "隐藏面板", self.hide_clicked),
        ):
            b = QPushButton(glyph)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(tip)
            b.setFixedSize(24, 24)
            b.setStyleSheet(_ICON_BTN_STYLE)
            b.clicked.connect(sig)
            hl.addWidget(b)
        root.addWidget(header)

        # Always-on shortcut hints so the binding is discoverable without
        # opening settings.
        self.hints = QLabel()
        self.hints.setWordWrap(True)
        self.hints.setStyleSheet(
            "QLabel{color:#7f8b9e;font-size:11px;background:rgba(255,255,255,0.04);"
            "border-radius:4px;padding:3px 6px;}"
        )
        root.addWidget(self.hints)

        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMaximumHeight(150)
        self.preview.setStyleSheet("background:rgba(0,0,0,0.25);border-radius:6px;")
        self.preview.hide()
        root.addWidget(self.preview)

        self.answer = QTextBrowser()
        self.answer.setOpenExternalLinks(False)
        self.answer.setStyleSheet(
            "QTextBrowser{background:transparent;color:#e8eaed;border:none;}"
        )
        self._apply_font()
        self.answer.document().setDefaultStyleSheet(
            "code{background:rgba(255,255,255,0.12);padding:1px 4px;border-radius:4px;}"
            "pre{background:rgba(0,0,0,0.35);padding:8px;border-radius:6px;}"
            "a{color:#7fb2ff;}"
        )
        self.answer.setPlaceholderText("截取屏幕后，回答会显示在这里。")
        root.addWidget(self.answer, 1)

        self.status = QLabel("就绪")
        self.status.setStyleSheet("color:#9aa3b2;font-size:12px;")
        root.addWidget(self.status)

        footer = QHBoxLayout()
        self.follow_input = QLineEdit()
        self.follow_input.setPlaceholderText("针对这张截图追问…")
        self.follow_input.setStyleSheet(
            "QLineEdit{background:rgba(255,255,255,0.10);color:#f2f4f8;"
            "border:1px solid rgba(255,255,255,0.15);border-radius:6px;padding:6px;}"
        )
        self.follow_input.returnPressed.connect(self._emit_follow)
        btn_ask = QPushButton("追问")
        btn_copy = QPushButton("复制")
        for b in (btn_ask, btn_copy):
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(
                "QPushButton{color:#0b1220;background:#7fb2ff;border:none;"
                "border-radius:5px;padding:4px 9px;font-size:12px;font-weight:600;}"
                "QPushButton:hover{background:#9cc4ff;}"
            )
            b.setFixedHeight(24)
        btn_ask.clicked.connect(self._emit_follow)
        btn_copy.clicked.connect(self._copy)
        footer.addWidget(self.follow_input, 1)
        footer.addWidget(btn_ask)
        footer.addWidget(btn_copy)
        root.addLayout(footer)

        self.grip = QSizeGrip(self)
        self.grip.setFixedSize(12, 12)
        grip_row = QHBoxLayout()
        grip_row.setContentsMargins(0, 0, 0, 0)
        grip_row.addStretch(1)
        grip_row.addWidget(self.grip)
        root.addLayout(grip_row)

    def set_hotkeys(self, hotkeys: dict[str, str]) -> None:
        """Refresh the shortcut hint strip from the current bindings."""
        self._hotkeys = dict(hotkeys or {})

        def show(key: str) -> str:
            return _pretty(self._hotkeys.get(key, ""))

        self.hints.setText(
            f"识别 {show('snip')}   隐藏 {show('toggle_panel')}   "
            f"自动 {show('toggle_auto')}"
        )

    def _emit_follow(self):
        text = self.follow_input.text().strip()
        if text:
            self.follow_input.clear()
            self.follow_up.emit(text)

    def _copy(self):
        QApplication.clipboard().setText(self.answer.toPlainText())
        self.set_status("已复制到剪贴板")

    def _on_opacity(self, value: int):
        self._bg_alpha = value / 100.0
        self.update()

    def set_opacity(self, value: float):
        self._bg_alpha = value
        self.opacity_slider.setValue(int(value * 100))
        self.update()

    def opacity(self) -> float:
        return self._bg_alpha

    def _apply_font(self):
        """Apply the configured family and size to the answer area."""
        from PySide6.QtGui import QFont

        font = QFont(self._font_family or "Microsoft YaHei UI")
        font.setPointSize(max(9, min(28, int(self._font_size))))
        self.answer.setFont(font)

    def set_font(self, family: str = "", size: int = 13) -> None:
        self._font_family = family
        self._font_size = size
        self._apply_font()

    def font_family(self) -> str:
        return self._font_family

    def font_size(self) -> int:
        return self._font_size

    def set_click_through(self, enable: bool) -> bool:
        """Let clicks fall through to the window underneath."""
        self._click_through = bool(enable)
        return self._apply_click_through()

    def click_through(self) -> bool:
        return self._click_through

    def _apply_click_through(self) -> bool:
        return winproc.set_click_through(int(self.winId()), self._click_through)

    def set_capture_protection(self, enable: bool) -> bool:
        """Hide this panel from screen capture (OBS, screenshots, screen share)."""
        self._capture_protection = bool(enable)
        return self._apply_capture_protection()

    def capture_protection(self) -> bool:
        return self._capture_protection

    def _apply_capture_protection(self) -> bool:
        hwnd = int(self.winId())  # winId() creates the native window if needed
        return winproc.protect_window(hwnd, self._capture_protection)

    def set_answer(self, markdown: str):
        self.answer.setMarkdown(markdown)

    def set_status(self, text: str):
        self.status.setText(text)

    def set_preview(self, pixmap: QPixmap | None):
        if pixmap is None or pixmap.isNull():
            self.preview.hide()
            return
        scaled = pixmap.scaledToWidth(
            max(200, self.width() - 40), Qt.SmoothTransformation
        )
        if scaled.height() > 150:
            scaled = scaled.scaledToHeight(150, Qt.SmoothTransformation)
        self.preview.setPixmap(scaled)
        self.preview.show()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(self.rect().adjusted(0, 0, -1, -1), 12, 12)
        alpha = int(max(0.0, min(1.0, self._bg_alpha)) * 255)
        p.fillPath(path, QColor(24, 27, 34, alpha))
        p.setPen(QColor(255, 255, 255, 40))
        p.drawPath(path)

    def showEvent(self, ev):
        if not self._placed:
            screen = QApplication.primaryScreen().availableGeometry()
            self.move(screen.right() - self.width() - 24, screen.top() + 40)
            self._placed = True
        super().showEvent(ev)
        self.force_top()
        self._apply_capture_protection()
        self._apply_click_through()

    def force_top(self):
        """Force the frameless window visible and topmost even when another app is foreground."""
        hwnd = int(self.winId())
        u = ctypes.windll.user32
        u.ShowWindow(hwnd, 5)  # SW_SHOW
        SWP = 0x0001 | 0x0002 | 0x0010 | 0x0040  # NOSIZE | NOMOVE | NOACTIVATE | SHOWWINDOW
        u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, SWP)  # HWND_TOPMOST
