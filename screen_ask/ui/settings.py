"""Settings dialog: tabbed, dark-themed, compact.

Tabs keep the dialog short; a dark palette matches the panel so hotkey
buttons and labels stay legible (the old light theme made them white-on-white).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox,
    QTabWidget, QVBoxLayout, QWidget,
)

from .. import ocr
from ..hotkeys import parse_hotkey

KNOWN_MODELS = [
    "qwen4-max", "deepseek-v4-pro", "deepseek-v4.1-flash",
    "glm-5.3-flash", "glm-5.4", "kimi-k3.1-pro",
]

_DIALOG_QSS = """
QDialog{background:#181b22;}
QLabel{color:#cdd3de;font-size:12px;}
QGroupBox{color:#9aa3b2;border:1px solid rgba(255,255,255,0.12);
  border-radius:6px;margin-top:10px;padding-top:4px;font-size:12px;}
QGroupBox::title{subcontrol-origin:margin;left:8px;padding:0 4px;}
QLineEdit,QPlainTextEdit,QComboBox,QSpinBox{
  background:rgba(255,255,255,0.08);color:#eef1f6;
  border:1px solid rgba(255,255,255,0.18);border-radius:4px;padding:4px;}
QComboBox QAbstractItemView{background:#20242c;color:#eef1f6;}
QCheckBox{color:#cdd3de;font-size:12px;}
QTabWidget::pane{border:1px solid rgba(255,255,255,0.12);border-radius:6px;top:-1px;}
QTabBar::tab{background:rgba(255,255,255,0.06);color:#9aa3b2;
  padding:6px 14px;margin-right:2px;border-top-left-radius:4px;border-top-right-radius:4px;}
QTabBar::tab:selected{background:rgba(127,178,255,0.28);color:#eef1f6;}
QPushButton{color:#cdd3de;background:rgba(255,255,255,0.08);
  border:1px solid rgba(255,255,255,0.15);border-radius:4px;padding:5px 12px;}
QPushButton:hover{background:rgba(255,255,255,0.16);color:#ffffff;}
"""


class HotkeyEdit(QPushButton):
    """Button that records the next key or mouse-side-button press."""

    changed = Signal(str)

    def __init__(self, combo: str = "", parent=None):
        super().__init__(parent)
        self._combo = combo
        self._recording = False
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(150)
        self.clicked.connect(self._toggle)
        self._refresh()

    def combo(self) -> str:
        return self._combo

    def set_combo(self, combo: str) -> None:
        self._combo = combo
        self._recording = False
        self._refresh()

    def _toggle(self):
        self._recording = not self._recording
        self._refresh()

    def _refresh(self):
        if self._recording:
            self.setText("请按下新的快捷键…")
            self.setStyleSheet(
                "QPushButton{color:#0b1220;background:#7fb2ff;border:none;"
                "border-radius:4px;padding:6px 10px;font-weight:600;}"
            )
        else:
            self.setText(self._combo or "点击设置")
            self.setStyleSheet(
                "QPushButton{text-align:left;color:#eef1f6;"
                "background:rgba(255,255,255,0.10);"
                "border:1px solid rgba(255,255,255,0.25);border-radius:4px;"
                "padding:6px 10px;font-size:12px;}"
                "QPushButton:hover{background:rgba(255,255,255,0.20);}"
            )

    def keyPressEvent(self, ev):
        if not self._recording:
            return super().keyPressEvent(ev)
        key = ev.key()
        if key in (Qt.Key_Escape, Qt.Key_Cancel):
            self._recording = False
            self._refresh()
            return
        if key in (Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta):
            return
        name = _qt_key_name(key)
        if not name:
            return
        combo = "+".join(_qt_mods(ev.modifiers()) + [name])
        if parse_hotkey(combo):
            self.set_combo(combo)
            self.changed.emit(combo)

    def mousePressEvent(self, ev):
        if not self._recording:
            return super().mousePressEvent(ev)
        name = {
            Qt.XButton1: "mouse4",
            Qt.XButton2: "mouse5",
            Qt.MiddleButton: "middle",
        }.get(ev.button())
        if not name:
            return super().mousePressEvent(ev)
        combo = "+".join(_qt_mods(ev.modifiers()) + [name])
        self.set_combo(combo)
        self.changed.emit(combo)


def _qt_mods(mods) -> list[str]:
    out = []
    if mods & Qt.ControlModifier:
        out.append("ctrl")
    if mods & Qt.AltModifier:
        out.append("alt")
    if mods & Qt.ShiftModifier:
        out.append("shift")
    if mods & Qt.MetaModifier:
        out.append("win")
    return out


def _qt_key_name(key: int) -> str | None:
    special = {
        Qt.Key_Space: "space", Qt.Key_Return: "enter", Qt.Key_Enter: "enter",
        Qt.Key_Tab: "tab", Qt.Key_Backspace: "backspace",
        Qt.Key_Insert: "insert", Qt.Key_Delete: "delete",
        Qt.Key_Home: "home", Qt.Key_End: "end",
        Qt.Key_PageUp: "pageup", Qt.Key_PageDown: "pagedown",
        Qt.Key_Up: "up", Qt.Key_Down: "down",
        Qt.Key_Left: "left", Qt.Key_Right: "right",
    }
    if key in special:
        return special[key]
    if Qt.Key_F1 <= key <= Qt.Key_F12:
        return f"f{key - Qt.Key_F1 + 1}"
    if Qt.Key_A <= key <= Qt.Key_Z:
        return chr(key).lower()
    if Qt.Key_0 <= key <= Qt.Key_9:
        return chr(key)
    return None


class SettingsDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("ScreenCompanion 设置")
        self.setStyleSheet(_DIALOG_QSS)
        self.setFixedSize(560, 480)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self._build()
        self._load()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        tabs = QTabWidget()
        layout.addWidget(tabs, 1)

        # --- tab 1: API ---
        t_api = QWidget()
        f = QFormLayout(t_api)
        self.base_url = QLineEdit()
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.Password)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItems(KNOWN_MODELS)
        self.timeout = QSpinBox()
        self.timeout.setRange(10, 600)
        self.timeout.setSuffix(" 秒")
        f.addRow("Base URL", self.base_url)
        f.addRow("API Key", self.api_key)
        f.addRow("模型", self.model)
        f.addRow("请求超时", self.timeout)
        tabs.addTab(t_api, "接口")

        # --- tab 2: capture / auto ---
        t_cap = QWidget()
        f = QFormLayout(t_cap)
        self.use_vision = QCheckBox("直接发送截图给视觉模型")
        self.ocr_fallback = QCheckBox("视觉失败时回退到本地 OCR")
        self.protect_capture = QCheckBox("禁止录屏 / 截图捕获此面板")
        self.auto_on = QCheckBox("启用自动模式（按间隔自动识别）")
        self.auto_interval = QLineEdit()
        self.auto_interval.setValidator(QIntValidator(2, 300))
        self.auto_interval.setPlaceholderText("秒")
        self.max_side = QSpinBox()
        self.max_side.setRange(640, 4096)
        self.max_side.setSingleStep(160)
        self.max_side.setSuffix(" px")
        f.addRow(self.use_vision)
        f.addRow(self.ocr_fallback)
        f.addRow(self.protect_capture)
        f.addRow(self.auto_on)
        f.addRow("自动截取间隔(秒)", self.auto_interval)
        f.addRow("截图最长边", self.max_side)
        tabs.addTab(t_cap, "识别")

        # --- tab 3: display ---
        t_disp = QWidget()
        f = QFormLayout(t_disp)
        self.font_family = QComboBox()
        self.font_family.setEditable(True)
        self.font_family.addItems([
            "Microsoft YaHei UI", "Microsoft YaHei", "SimHei", "SimSun",
            "KaiTi", "FangSong", "DengXian", "Source Han Sans SC",
        ])
        self.font_size = QSpinBox()
        self.font_size.setRange(9, 28)
        self.font_size.setSuffix(" pt")
        self.click_through = QCheckBox("鼠标穿透（点击落到下面的窗口）")
        f.addRow("字体", self.font_family)
        f.addRow("字号", self.font_size)
        f.addRow(self.click_through)
        tabs.addTab(t_disp, "显示")

        # --- tab 4: hotkeys ---
        t_hk = QWidget()
        v = QVBoxLayout(t_hk)
        hint = QLabel("点按钮 → 按新组合键 → 自动填入；Esc 取消；鼠标侧键直接按。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#9aa3b2;")
        v.addWidget(hint)
        f = QFormLayout()
        self.hk_snip = HotkeyEdit()
        self.hk_panel = HotkeyEdit()
        self.hk_input = HotkeyEdit()
        self.hk_auto = HotkeyEdit()
        f.addRow("全屏识别", self.hk_snip)
        f.addRow("显示/隐藏面板", self.hk_panel)
        f.addRow("跳到输入框", self.hk_input)
        f.addRow("开关自动模式", self.hk_auto)
        v.addLayout(f)
        self.hk_conflict = QLabel("")
        self.hk_conflict.setWordWrap(True)
        self.hk_conflict.setStyleSheet("color:#ff8a80;")
        v.addWidget(self.hk_conflict)
        v.addStretch(1)
        for edit in (self.hk_snip, self.hk_panel, self.hk_input, self.hk_auto):
            edit.changed.connect(lambda _=None: self._check_conflicts())
        tabs.addTab(t_hk, "快捷键")

        # --- tab 5: license + prompt ---
        t_misc = QWidget()
        v = QVBoxLayout(t_misc)
        from .. import license as _lic
        ok, info = _lic.status()
        self.lic_label = QLabel(self._lic_text(ok, info))
        self.lic_label.setWordWrap(True)
        v.addWidget(self.lic_label)
        btn_lic = QPushButton("输入激活码")
        btn_lic.clicked.connect(self._open_activate)
        v.addWidget(btn_lic)
        v.addWidget(QLabel("助手提示词"))
        self.prompt = QPlainTextEdit()
        v.addWidget(self.prompt, 1)
        tabs.addTab(t_misc, "授权/提示词")

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def _lic_text(ok, info) -> str:
        if not ok:
            return f"未激活（{info}）"
        bound = f"，绑定本机 {info['mid']}" if info.get("mid") else "，不绑定机器"
        return f"已激活：{info['name']}，有效期至 {info['exp']}{bound}"

    def _load(self):
        c = self.config
        self.base_url.setText(c["base_url"])
        self.api_key.setText(c["api_key"])
        self.model.setCurrentText(c["model"])
        self.timeout.setValue(int(c["request_timeout_sec"]))
        self.use_vision.setChecked(bool(c["use_vision"]))
        self.ocr_fallback.setChecked(bool(c["ocr_fallback"]))
        self.protect_capture.setChecked(bool(c.get("protect_from_capture", True)))
        self.auto_on.setChecked(bool(c.get("auto_on", False)))
        self.auto_interval.setText(str(int(c["auto_interval_sec"])))
        self.max_side.setValue(int(c["max_image_side"]))
        self.font_family.setCurrentText(c.get("font_family") or "Microsoft YaHei UI")
        self.font_size.setValue(int(c.get("font_size", 12)))
        self.click_through.setChecked(bool(c.get("click_through", False)))
        hk = c["hotkeys"]
        self.hk_snip.set_combo(hk["snip"])
        self.hk_panel.set_combo(hk["toggle_panel"])
        self.hk_input.set_combo(hk.get("focus_input", "ctrl+alt+f"))
        self.hk_auto.set_combo(hk["toggle_auto"])
        self.prompt.setPlainText(c["system_prompt"])
        self._check_conflicts()

    def _open_activate(self):
        from .activate import ActivateDialog
        from .. import license as _lic

        if ActivateDialog(self).exec():
            self.lic_label.setText(self._lic_text(*_lic.status()))

    def _check_conflicts(self):
        edits = [
            ("全屏识别", self.hk_snip),
            ("显示/隐藏面板", self.hk_panel),
            ("跳到输入框", self.hk_input),
            ("开关自动模式", self.hk_auto),
        ]
        seen: dict[str, str] = {}
        problems = []
        for label, edit in edits:
            combo = edit.combo()
            if not combo:
                continue
            if not parse_hotkey(combo):
                problems.append(f"{label}：无法识别 {combo}")
                continue
            if combo in seen:
                problems.append(f"{label} 与 {seen[combo]} 都是 {combo}")
            else:
                seen[combo] = label
        self.hk_conflict.setText("；".join(problems))

    def _save(self):
        c = self.config
        c["base_url"] = self.base_url.text().strip()
        c["api_key"] = self.api_key.text().strip()
        c["model"] = self.model.currentText().strip()
        c["request_timeout_sec"] = self.timeout.value()
        c["use_vision"] = self.use_vision.isChecked()
        c["ocr_fallback"] = self.ocr_fallback.isChecked()
        c["protect_from_capture"] = self.protect_capture.isChecked()
        c["auto_on"] = self.auto_on.isChecked()
        try:
            c["auto_interval_sec"] = max(2, min(300, int(self.auto_interval.text())))
        except ValueError:
            c["auto_interval_sec"] = int(c.get("auto_interval_sec", 6))
        c["max_image_side"] = self.max_side.value()
        c["font_family"] = self.font_family.currentText().strip()
        c["font_size"] = self.font_size.value()
        c["click_through"] = self.click_through.isChecked()
        c["hotkeys"] = {
            "snip": self.hk_snip.combo(),
            "toggle_panel": self.hk_panel.combo(),
            "focus_input": self.hk_input.combo(),
            "toggle_auto": self.hk_auto.combo(),
        }
        if self.hk_conflict.text():
            return
        c["system_prompt"] = self.prompt.toPlainText().strip()
        c.save()
        self.accept()
