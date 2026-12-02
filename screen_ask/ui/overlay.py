"""Floating, semi-transparent, always-on-top answer panel."""
from __future__ import annotations

import ctypes

from PySide6.QtCore import Qt, Signal, QPoint, QRect, QSize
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

# Footer actions: readable but low contrast, so they do not pull the eye away
# from the answer.
_ACTION_BTN_STYLE = (
    "QPushButton{color:#b9c2d0;background:rgba(255,255,255,0.05);"
    "border:1px solid rgba(255,255,255,0.07);border-radius:4px;"
    "padding:4px 10px;font-size:12px;}"
    "QPushButton:hover{background:rgba(255,255,255,0.13);color:#eef1f6;}"
    "QPushButton:pressed{background:rgba(255,255,255,0.20);}"
)

_ACTION_BTN_STYLE_CLEAR = (
    "QPushButton{color:#e8ecf3;background:transparent;"
    "border:1px solid rgba(255,255,255,0.18);border-radius:4px;"
    "padding:4px 10px;font-size:12px;}"
    "QPushButton:hover{background:rgba(0,0,0,0.35);color:#ffffff;}"
)

_HINTS_STYLE = (
    "QLabel{color:#7f8b9e;font-size:11px;background:rgba(255,255,255,0.04);"
    "border-radius:4px;padding:3px 6px;}"
)
_HINTS_STYLE_CLEAR = (
    "QLabel{color:#cfd6e2;font-size:11px;background:transparent;padding:3px 6px;}"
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
        self._panel.setFocus(Qt.MouseFocusReason)
        self._panel.activateWindow()
        if ev.button() == Qt.LeftButton:
            self._drag = ev.globalPosition().toPoint() - self._panel.frameGeometry().topLeft()

    def mouseMoveEvent(self, ev):
        if self._drag is not None and ev.buttons() & Qt.LeftButton:
            self._panel.move(ev.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, ev):
        self._drag = None


_RESIZE_MARGIN = 8
_RESIZE_MIN = QSize(340, 240)

_EDGE_CURSORS = {
    "left": Qt.SizeHorCursor, "right": Qt.SizeHorCursor,
    "top": Qt.SizeVerCursor, "bottom": Qt.SizeVerCursor,
    "topleft": Qt.SizeFDiagCursor, "bottomright": Qt.SizeFDiagCursor,
    "topright": Qt.SizeBDiagCursor, "bottomleft": Qt.SizeBDiagCursor,
}


def _cursor_for_edge(edge: str):
    return _EDGE_CURSORS.get(edge, Qt.ArrowCursor)


class _Resizer:
    """Edge and corner hit-testing for a frameless window."""

    def __init__(self, panel: "AnswerPanel"):
        self._panel = panel
        self._edge: str | None = None
        self._start_pos = QPoint()
        self._start_geom = QRect()

    def edge_at(self, pos: QPoint) -> str | None:
        w, h = self._panel.width(), self._panel.height()
        m = _RESIZE_MARGIN
        left = pos.x() <= m
        right = pos.x() >= w - m
        top = pos.y() <= m
        bottom = pos.y() >= h - m
        if top and left:
            return "topleft"
        if top and right:
            return "topright"
        if bottom and left:
            return "bottomleft"
        if bottom and right:
            return "bottomright"
        if left:
            return "left"
        if right:
            return "right"
        if top:
            return "top"
        if bottom:
            return "bottom"
        return None

    def begin(self, pos: QPoint, edge: str) -> None:
        self._edge = edge
        self._start_pos = self._panel.mapToGlobal(pos)
        self._start_geom = self._panel.geometry()

    def update(self, global_pos: QPoint) -> None:
        if not self._edge:
            return
        dx = global_pos.x() - self._start_pos.x()
        dy = global_pos.y() - self._start_pos.y()
        g = QRect(self._start_geom)
        e = self._edge

        if "right" in e:
            g.setRight(g.right() + dx)
        if "bottom" in e:
            g.setBottom(g.bottom() + dy)
        if "left" in e:
            g.setLeft(g.left() + dx)
        if "top" in e:
            g.setTop(g.top() + dy)

        # enforce the minimum size, keeping the dragged edge anchored
        if g.width() < _RESIZE_MIN.width():
            if "left" in e:
                g.setLeft(g.right() - _RESIZE_MIN.width() + 1)
            else:
                g.setRight(g.left() + _RESIZE_MIN.width() - 1)
        if g.height() < _RESIZE_MIN.height():
            if "top" in e:
                g.setTop(g.bottom() - _RESIZE_MIN.height() + 1)
            else:
                g.setBottom(g.top() + _RESIZE_MIN.height() - 1)

        self._panel.setGeometry(g)

    def finish(self) -> None:
        self._edge = None


class AnswerPanel(QWidget):
    follow_up = Signal(str)
    settings_clicked = Signal()
    hide_clicked = Signal()
    history_clicked = Signal()
    capture_clicked = Signal()
    analyze_clicked = Signal()
    append_capture_clicked = Signal()
    new_session_clicked = Signal()

    def __init__(self, opacity: float = 0.9, font_family: str = "", font_size: int = 12):
        super().__init__()
        self._bg_alpha = opacity
        self._placed = False
        self._capture_protection = False
        self._font_family = font_family
        self._font_size = font_size
        self._click_through = False
        self._hotkeys: dict[str, str] = {}
        self._turns: list[dict] = []
        self._index = -1
        self._current_image = None
        self._origin = ""          # "" = live session, otherwise a label
        self._session_time = ""
        self._resizer = _Resizer(self)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(360, 260)
        self.resize(520, 600)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        header = self.header = _Header(self)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(4)
        title = QLabel("AI 陪伴助手")
        title.setStyleSheet("color:#f2f4f8;font-weight:600;font-size:13px;")
        hl.addWidget(title)
        hl.addStretch(1)
        btn_capture = QPushButton("⌗")
        btn_capture.setCursor(Qt.PointingHandCursor)
        btn_capture.setToolTip("截图识别（等同于快捷键）")
        btn_capture.setFixedSize(24, 24)
        btn_capture.setStyleSheet(_ICON_BTN_STYLE)
        btn_capture.clicked.connect(self.capture_clicked)
        hl.addWidget(btn_capture)
        btn_new = QPushButton("⊕")
        btn_new.setCursor(Qt.PointingHandCursor)
        btn_new.setToolTip("开启新会话（当前会话已保存，可在 ≣ 里翻回）")
        btn_new.setFixedSize(24, 24)
        btn_new.setStyleSheet(_ICON_BTN_STYLE)
        btn_new.clicked.connect(self.new_session_clicked)
        hl.addWidget(btn_new)
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(0, 100)
        self.opacity_slider.setValue(int(self._bg_alpha * 100))
        self.opacity_slider.setFixedWidth(64)
        self.opacity_slider.setToolTip("背景不透明度")
        self.opacity_slider.valueChanged.connect(self._on_opacity)
        hl.addWidget(self.opacity_slider)
        for glyph, tip, sig in (
            ("≣", "历史记录", self.history_clicked),
            ("⚙", "设置（含快捷键绑定）", self.settings_clicked),
        ):
            b = QPushButton(glyph)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(tip)
            b.setFixedSize(24, 24)
            b.setStyleSheet(_ICON_BTN_STYLE)
            b.clicked.connect(sig)
            hl.addWidget(b)
        self.btn_hide = QPushButton("—")
        self.btn_hide.setCursor(Qt.PointingHandCursor)
        self.btn_hide.setFixedSize(24, 24)
        self.btn_hide.setStyleSheet(_ICON_BTN_STYLE)
        self.btn_hide.clicked.connect(self.hide_clicked)
        hl.addWidget(self.btn_hide)
        root.addWidget(header)

        # Always-on shortcut hints so the binding is discoverable without
        # opening settings.
        self.hints = QLabel()
        self.hints.setWordWrap(True)
        self.hints.setStyleSheet(_HINTS_STYLE)
        root.addWidget(self.hints)

        self.answer = QTextBrowser()
        self.answer.setOpenExternalLinks(False)
        self.answer.setStyleSheet(
            "QTextBrowser{background:transparent;color:#e8eaed;border:none;}"
        )
        self._apply_font()
        self.answer.document().setDefaultStyleSheet(
            "h1{font-size:17px;color:#9cc4ff;margin:10px 0 6px 0;}"
            "h2{font-size:15px;color:#9cc4ff;margin:10px 0 6px 0;}"
            "h3{font-size:13px;color:#b9d4ff;margin:8px 0 4px 0;}"
            "p{margin:4px 0;}"
            "li{margin:2px 0;}"
            "pre{background:rgba(0,0,0,0.45);padding:8px;border-radius:6px;"
            "font-family:'Consolas','Courier New',monospace;font-size:12px;}"
            "code{background:rgba(255,255,255,0.12);padding:1px 4px;border-radius:4px;"
            "font-family:'Consolas','Courier New',monospace;}"
            "blockquote{color:#9aa3b2;margin-left:10px;}"
            "a{color:#7fb2ff;}"
        )
        self.answer.setPlaceholderText("截取屏幕后，回答会显示在这里。")

        # Navigation: thumbnail of the current turn plus previous / next.
        nav = QHBoxLayout()
        nav.setSpacing(4)
        self.thumb_btn = QPushButton()
        self.thumb_btn.setToolTip("点击放大截图")
        self.thumb_btn.setCursor(Qt.PointingHandCursor)
        self.thumb_btn.setFixedSize(76, 44)
        self.thumb_btn.setStyleSheet(
            "QPushButton{background:rgba(0,0,0,0.25);border:1px solid rgba(255,255,255,0.10);"
            "border-radius:3px;padding:0;}"
            "QPushButton:hover{border:1px solid rgba(127,178,255,0.55);}"
        )
        self.thumb_btn.clicked.connect(self._show_full_image)
        self.thumb_btn.hide()
        nav.addWidget(self.thumb_btn)
        self.page_label = QLabel("")
        self.page_label.setStyleSheet("color:#7f8b9e;font-size:11px;")
        nav.addWidget(self.page_label)
        nav.addStretch(1)
        self.btn_prev = QPushButton("‹")
        self.btn_next = QPushButton("›")
        for b, tip in ((self.btn_prev, "上一条回答"), (self.btn_next, "下一条回答")):
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(tip)
            b.setFixedSize(22, 22)
            b.setStyleSheet(_ICON_BTN_STYLE)
            b.hide()
        self.btn_prev.clicked.connect(lambda: self.show_turn(self._index - 1))
        self.btn_next.clicked.connect(lambda: self.show_turn(self._index + 1))
        nav.addWidget(self.btn_prev)
        nav.addWidget(self.btn_next)
        root.addLayout(nav)

        root.addWidget(self.answer, 1)

        self.status = QLabel("就绪")
        self.status.setStyleSheet("color:#9aa3b2;font-size:12px;")
        root.addWidget(self.status)

        footer = QHBoxLayout()
        footer.setSpacing(6)
        self.btn_append = QPushButton("补充截图")
        self.btn_append.setToolTip("截图没截全？再截一张，接在当前会话里继续问")
        self.btn_analyze = QPushButton("分析报错")
        self.btn_analyze.setToolTip("重新读取当前画面，定位报错原因并给出修复步骤")
        self.btn_detail = QPushButton("补充细节")
        self.btn_detail.setToolTip("针对同一张截图，要求更详细、更展开的说明")
        for b in (self.btn_append, self.btn_analyze, self.btn_detail):
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(_ACTION_BTN_STYLE)
            b.setFixedHeight(26)
            b.setMinimumWidth(0)
        self.btn_append.clicked.connect(self.append_capture_clicked)
        self.btn_analyze.clicked.connect(self.analyze_clicked)
        self.btn_detail.clicked.connect(self._ask_detail)
        footer.addWidget(self.btn_append, 1)
        footer.addWidget(self.btn_analyze, 1)
        footer.addWidget(self.btn_detail, 1)
        root.addLayout(footer)

        # Free-text follow-up: type a question about the current screenshot.
        ask_row = QHBoxLayout()
        ask_row.setSpacing(6)
        self.ask_input = QLineEdit()
        self.ask_input.setPlaceholderText("针对当前截图输入问题，回车发送…")
        self.ask_input.setStyleSheet(
            "QLineEdit{background:rgba(255,255,255,0.07);color:#eef1f6;"
            "border:1px solid rgba(255,255,255,0.10);border-radius:4px;"
            "padding:5px 8px;font-size:12px;}"
            "QLineEdit:focus{border:1px solid rgba(127,178,255,0.55);"
            "background:rgba(255,255,255,0.10);}"
        )
        self.ask_input.returnPressed.connect(self._emit_ask)
        self.btn_ask = QPushButton("发送")
        self.btn_ask.setCursor(Qt.PointingHandCursor)
        self.btn_ask.setStyleSheet(_ACTION_BTN_STYLE)
        self.btn_ask.setFixedHeight(26)
        self.btn_ask.clicked.connect(self._emit_ask)
        ask_row.addWidget(self.ask_input, 1)
        ask_row.addWidget(self.btn_ask)
        root.addLayout(ask_row)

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
            f"输入 {show('focus_input')}   自动 {show('toggle_auto')}"
        )
        self.btn_hide.setToolTip(
            f"隐藏面板\n恢复：按 {show('toggle_panel')}，或双击托盘图标"
        )
        self.page_label.setToolTip(
            "翻页：Alt + ← / →\n"
            "聚焦输入框：Alt + Enter\n"
            "隐藏面板：Esc"
        )

    def _emit_ask(self):
        text = self.ask_input.text().strip()
        if text:
            self.ask_input.clear()
            self.follow_up.emit(text)

    def focus_input(self):
        """Jump to the question box so the user can type immediately."""
        self.show()
        self.raise_()
        self.activateWindow()
        self.ask_input.setFocus()
        self.ask_input.selectAll()

    def _ask_detail(self):
        self.follow_up.emit(
            "请针对同一张截图展开说明：补充关键细节、推理过程和容易忽略的地方"
        )

    def _on_opacity(self, value: int):
        self._bg_alpha = value / 100.0
        self._apply_text_contrast()
        self.update()

    def set_opacity(self, value: float):
        """Set background opacity only; text stays fully opaque.

        Fading the whole window makes the answer unreadable. The fill alpha
        changes here while the text keeps its own colour, so a low setting
        gives a see-through panel with legible content.
        """
        self._bg_alpha = value
        self.opacity_slider.setValue(int(value * 100))
        self._apply_text_contrast()
        self.update()

    def _apply_text_contrast(self) -> None:
        """Keep controls legible when the background is very transparent."""
        if not hasattr(self, "btn_prev"):
            return
        # Text colour is chosen for the background behind it: a near-opaque
        # panel keeps the soft palette, a see-through one gets brighter text.
        bright = self._bg_alpha < 0.65
        color = "#ffffff" if bright else "#cdd6e4"
        self.btn_prev.setStyleSheet(_ICON_BTN_STYLE.replace("#cdd6e4", color))
        self.btn_next.setStyleSheet(_ICON_BTN_STYLE.replace("#cdd6e4", color))
        self.btn_hide.setStyleSheet(_ICON_BTN_STYLE.replace("#cdd6e4", color))
        # With little or no shell behind it, text needs its own contrast.
        # A soft dark shadow keeps it readable over any desktop content.
        if self._bg_alpha < 0.5:
            from PySide6.QtWidgets import QGraphicsDropShadowEffect
            from PySide6.QtGui import QColor as _QC

            if self.answer.graphicsEffect() is None:
                fx = QGraphicsDropShadowEffect(self.answer)
                fx.setBlurRadius(6)
                fx.setOffset(0, 1)
                fx.setColor(_QC(0, 0, 0, 220))
                self.answer.setGraphicsEffect(fx)
        else:
            self.answer.setGraphicsEffect(None)
        self._apply_shell_mode()

    def _apply_shell_mode(self) -> None:
        """At zero opacity the shell is gone; strip child backgrounds too."""
        if not hasattr(self, "btn_append"):
            return
        clear = self._bg_alpha <= 0.02
        self.hints.setStyleSheet(_HINTS_STYLE_CLEAR if clear else _HINTS_STYLE)
        style = _ACTION_BTN_STYLE_CLEAR if clear else _ACTION_BTN_STYLE
        for b in (self.btn_append, self.btn_analyze, self.btn_detail, self.btn_ask):
            b.setStyleSheet(style)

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
        self._format_tables()

    def _format_tables(self) -> None:
        """Qt markdown tables render borderless; give them a light grid."""
        from PySide6.QtGui import QColor, QTextTable

        def walk(frame):
            for child in frame.childFrames():
                if isinstance(child, QTextTable):
                    fmt = child.format()
                    fmt.setBorder(1)
                    fmt.setBorderBrush(QColor(255, 255, 255, 60))
                    fmt.setCellPadding(6)
                    fmt.setCellSpacing(0)
                    child.setFormat(fmt)
                walk(child)

        walk(self.answer.document().rootFrame())

    def add_turn(self, question: str, answer: str, thumb_path: str, image) -> None:
        """Append a turn and jump to it, keeping earlier turns reachable."""
        self._turns.append({
            "question": question, "answer": answer,
            "thumb": thumb_path, "image": image,
        })
        self.show_turn(len(self._turns) - 1)

    def set_origin(self, label: str, time_text: str = "") -> None:
        """Mark whether the turns on screen are live or restored from history."""
        self._origin = label
        self._session_time = time_text
        self._refresh_page_label()

    def _refresh_page_label(self) -> None:
        n = len(self._turns)
        parts = []
        if self._origin:
            stamp = f" {self._session_time}" if self._session_time else ""
            parts.append(f"{self._origin}{stamp}")
        if n > 1:
            parts.append(f"{self._index + 1} / {n}")
        self.page_label.setText("   ".join(parts))

    def show_turn(self, index: int) -> None:
        if not self._turns:
            return
        self._index = max(0, min(index, len(self._turns) - 1))
        turn = self._turns[self._index]
        self.set_answer(turn["answer"])
        self._current_image = turn.get("image")
        self._set_thumbnail(turn.get("thumb"), turn.get("image"))
        n = len(self._turns)
        self._refresh_page_label()
        self.btn_prev.setVisible(n > 1)
        self.btn_next.setVisible(n > 1)
        self.btn_prev.setEnabled(self._index > 0)
        self.btn_next.setEnabled(self._index < n - 1)

    def _set_thumbnail(self, thumb_path: str, image) -> None:
        from pathlib import Path

        pm = None
        if thumb_path and Path(thumb_path).exists():
            pm = QPixmap(thumb_path)
        if (pm is None or pm.isNull()) and image is not None:
            buf = __import__("io").BytesIO()
            image.convert("RGB").save(buf, format="JPEG", quality=85)
            pm = QPixmap()
            pm.loadFromData(buf.getvalue())
        if pm is None or pm.isNull():
            self.thumb_btn.hide()
            return
        scaled = pm.scaled(76, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.thumb_btn.setIcon(QIcon(scaled))
        self.thumb_btn.setIconSize(scaled.size())
        self.thumb_btn.show()

    def _show_full_image(self):
        if self._current_image is None:
            return
        from .preview import PreviewDialog

        dlg = PreviewDialog(self._current_image, self)
        dlg.exec()

    def turn_count(self) -> int:
        return len(self._turns)

    def clear_turns(self) -> None:
        self._turns = []
        self._index = -1
        self._current_image = None
        self._origin = ""
        self._session_time = ""
        self.answer.clear()
        self.thumb_btn.hide()
        self.page_label.setText("")
        self.btn_prev.hide()
        self.btn_next.hide()

    def set_status(self, text: str):
        self.status.setText(text)

    def mousePressEvent(self, ev):
        # The panel shows without stealing focus; once the user clicks it,
        # take focus so the paging keys work.
        self.setFocus(Qt.MouseFocusReason)
        self.activateWindow()
        if ev.button() == Qt.LeftButton:
            edge = self._resizer.edge_at(ev.position().toPoint())
            if edge:
                self._resizer.begin(ev.position().toPoint(), edge)
                return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self._resizer._edge:
            self._resizer.update(ev.globalPosition().toPoint())
            return
        edge = self._resizer.edge_at(ev.position().toPoint())
        if edge:
            self.setCursor(_cursor_for_edge(edge))
        else:
            self.unsetCursor()
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev):
        if self._resizer._edge:
            self._resizer.finish()
            return
        super().mouseReleaseEvent(ev)

    def keyPressEvent(self, ev):
        """Panel-local keys. Only fire when the panel has focus."""
        key = ev.key()
        if key == Qt.Key_Escape:
            self.hide_clicked.emit()
            return
        if key in (Qt.Key_Left, Qt.Key_Right) and ev.modifiers() & Qt.AltModifier:
            if self._turns:
                self.show_turn(self._index + (-1 if key == Qt.Key_Left else 1))
            return
        if key in (Qt.Key_Return, Qt.Key_Enter) and ev.modifiers() & Qt.AltModifier:
            self.focus_input()
            return
        super().keyPressEvent(ev)

    def set_preview(self, pixmap: QPixmap | None):
        """Kept for API compatibility; the thumbnail is no longer shown."""
        return None

    def paintEvent(self, ev):
        alpha = int(max(0.0, min(1.0, self._bg_alpha)) * 255)
        if alpha <= 0:
            return  # shell-less mode: no background, no border at all
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(self.rect().adjusted(0, 0, -1, -1), 12, 12)
        # Background only. Text is drawn by the child widgets with their own
        # opaque colours, so a low alpha gives a see-through panel that is
        # still readable.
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
