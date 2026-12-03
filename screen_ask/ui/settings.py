"""Settings dialog: API endpoint, model, capture behaviour, hotkeys, prompt."""
from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox,
    QVBoxLayout,
)

from .. import ocr
from ..hotkeys import describe, parse_hotkey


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
                "border-radius:6px;padding:6px 10px;font-weight:600;}"
            )
        else:
            self.setText(self._combo or "点击设置")
            self.setStyleSheet(
                "QPushButton{text-align:left;color:#e8eaed;background:rgba(255,255,255,0.08);"
                "border:1px solid rgba(255,255,255,0.15);border-radius:6px;padding:6px 10px;}"
                "QPushButton:hover{background:rgba(255,255,255,0.16);}"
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
            return  # wait for the actual key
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
    """Map a Qt key code to the spelling parse_hotkey accepts."""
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


KNOWN_MODELS = [
    "qwen4-max", "deepseek-v4-pro", "deepseek-v4.1-flash",
    "glm-5.3-flash", "glm-5.4", "kimi-k3.1-pro",
]


class SettingsDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("ScreenAsk 设置")
        self.setMinimumWidth(520)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self._build()
        self._load()

    def _build(self):
        layout = QVBoxLayout(self)

        api_box = QGroupBox("API（OpenAI 兼容 Responses 接口）")
        api_form = QFormLayout(api_box)
        self.base_url = QLineEdit()
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.Password)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItems(KNOWN_MODELS)
        self.timeout = QSpinBox()
        self.timeout.setRange(10, 600)
        self.timeout.setSuffix(" 秒")
        api_form.addRow("Base URL", self.base_url)
        api_form.addRow("API Key", self.api_key)
        api_form.addRow("模型", self.model)
        api_form.addRow("请求超时", self.timeout)
        layout.addWidget(api_box)

        cap_box = QGroupBox("识别与自动模式")
        cap_form = QFormLayout(cap_box)
        self.use_vision = QCheckBox("直接发送截图给视觉模型（推荐）")
        self.ocr_fallback = QCheckBox("视觉失败时回退到本地 OCR")
        self.protect_capture = QCheckBox("禁止录屏 / 截图捕获此面板（WDA_EXCLUDEFROMCAPTURE）")
        self.protect_capture.setToolTip(
            "调用 Windows 原生 SetWindowDisplayAffinity，"
            "OBS、系统截图与多数会议共享将抓不到此面板。"
        )
        self.auto_interval = QSpinBox()
        self.auto_interval.setRange(2, 300)
        self.auto_interval.setSuffix(" 秒")
        self.max_side = QSpinBox()
        self.max_side.setRange(640, 4096)
        self.max_side.setSingleStep(160)
        self.max_side.setSuffix(" px")
        cap_form.addRow(self.use_vision)
        cap_form.addRow(self.ocr_fallback)
        cap_form.addRow(self.protect_capture)
        cap_form.addRow("自动截取间隔", self.auto_interval)
        cap_form.addRow("截图最长边", self.max_side)
        ocr_note = QLabel(
            "本地 OCR 已安装" if ocr.available()
            else "本地 OCR 未安装（可选：pip install rapidocr_onnxruntime）"
        )
        ocr_note.setStyleSheet("color:#888;")
        cap_form.addRow(ocr_note)
        layout.addWidget(cap_box)

        display_box = QGroupBox("显示")
        disp_form = QFormLayout(display_box)
        self.font_family = QComboBox()
        self.font_family.setEditable(True)
        self.font_family.addItems([
            "Microsoft YaHei UI", "Microsoft YaHei", "SimHei", "SimSun",
            "KaiTi", "FangSong", "DengXian", "Source Han Sans SC",
        ])
        self.font_size = QSpinBox()
        self.font_size.setRange(9, 28)
        self.font_size.setSuffix(" pt")
        disp_form.addRow("字体", self.font_family)
        disp_form.addRow("字号", self.font_size)
        self.click_through = QCheckBox("鼠标穿透（点击落到下面的窗口，面板只看不操作）")
        self.click_through.setToolTip(
            "开启后无法拖动面板，也无法使用面板上的按钮，需要用快捷键控制。"
        )
        disp_form.addRow(self.click_through)
        layout.addWidget(display_box)

        hk_box = QGroupBox("全局快捷键")
        hk_form = QFormLayout(hk_box)
        hint = QLabel(
            "点按钮 → 按下新的组合键 → 自动填入。Esc 取消。"
            "鼠标侧键直接按侧键即可绑定为 mouse4 / mouse5。"
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#8b95a5;font-size:12px;")
        hk_form.addRow(hint)
        self.hk_snip = HotkeyEdit()
        self.hk_panel = HotkeyEdit()
        self.hk_input = HotkeyEdit()
        self.hk_auto = HotkeyEdit()
        hk_form.addRow("全屏识别", self.hk_snip)
        hk_form.addRow("显示/隐藏面板", self.hk_panel)
        hk_form.addRow("跳到输入框", self.hk_input)
        hk_form.addRow("开关自动模式", self.hk_auto)
        self.hk_conflict = QLabel("")
        self.hk_conflict.setWordWrap(True)
        self.hk_conflict.setStyleSheet("color:#ff8a80;font-size:12px;")
        hk_form.addRow(self.hk_conflict)
        for edit in (self.hk_snip, self.hk_panel, self.hk_input, self.hk_auto):
            edit.changed.connect(lambda _=None: self._check_conflicts())
        layout.addWidget(hk_box)

        lic_box = QGroupBox("授权")
        lic_row = QHBoxLayout(lic_box)
        from .. import license as _lic
        ok, info = _lic.status()
        self.lic_label = QLabel(
            (f"已激活：{info['name']}，有效期至 {info['exp']}"
             + (f"，绑定本机 {info['mid']}" if info.get("mid") else "，不绑定机器"))
            if ok else f"未激活（{info}）"
        )
        self.lic_label.setWordWrap(True)
        lic_row.addWidget(self.lic_label, 1)
        btn_lic = QPushButton("输入激活码")
        btn_lic.clicked.connect(self._open_activate)
        lic_row.addWidget(btn_lic)
        layout.addWidget(lic_box)

        prompt_box = QGroupBox("助手提示词")
        pv = QVBoxLayout(prompt_box)
        self.prompt = QPlainTextEdit()
        self.prompt.setMinimumHeight(90)
        pv.addWidget(self.prompt)
        layout.addWidget(prompt_box)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load(self):
        c = self.config
        self.base_url.setText(c["base_url"])
        self.api_key.setText(c["api_key"])
        self.model.setCurrentText(c["model"])
        self.timeout.setValue(int(c["request_timeout_sec"]))
        self.use_vision.setChecked(bool(c["use_vision"]))
        self.ocr_fallback.setChecked(bool(c["ocr_fallback"]))
        self.protect_capture.setChecked(bool(c.get("protect_from_capture", True)))
        self.auto_interval.setValue(int(c["auto_interval_sec"]))
        self.max_side.setValue(int(c["max_image_side"]))
        self.font_family.setCurrentText(c.get("font_family") or "Microsoft YaHei UI")
        self.font_size.setValue(int(c.get("font_size", 13)))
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

        dlg = ActivateDialog(self)
        if dlg.exec():
            ok, info = _lic.status()
            self.lic_label.setText(
                (f"已激活：{info['name']}，有效期至 {info['exp']}"
                 + (f"，绑定本机 {info['mid']}" if info.get("mid") else "，不绑定机器"))
                if ok else f"未激活（{info}）"
            )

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
        c["auto_interval_sec"] = self.auto_interval.value()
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
            self.hk_conflict.setStyleSheet("color:#ff8a80;font-size:12px;font-weight:600;")
            return
        c["system_prompt"] = self.prompt.toPlainText().strip()
        c.save()
        self.accept()
