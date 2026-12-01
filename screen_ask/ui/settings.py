"""Settings dialog: API endpoint, model, capture behaviour, hotkeys, prompt."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox,
    QLabel, QLineEdit, QPlainTextEdit, QSpinBox, QVBoxLayout,
)

from .. import ocr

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
        self.auto_interval = QSpinBox()
        self.auto_interval.setRange(2, 300)
        self.auto_interval.setSuffix(" 秒")
        self.max_side = QSpinBox()
        self.max_side.setRange(640, 4096)
        self.max_side.setSingleStep(160)
        self.max_side.setSuffix(" px")
        cap_form.addRow(self.use_vision)
        cap_form.addRow(self.ocr_fallback)
        cap_form.addRow("自动截取间隔", self.auto_interval)
        cap_form.addRow("截图最长边", self.max_side)
        ocr_note = QLabel(
            "本地 OCR 已安装" if ocr.available()
            else "本地 OCR 未安装（可选：pip install rapidocr_onnxruntime）"
        )
        ocr_note.setStyleSheet("color:#888;")
        cap_form.addRow(ocr_note)
        layout.addWidget(cap_box)

        hk_box = QGroupBox("全局快捷键")
        hk_form = QFormLayout(hk_box)
        self.hk_snip = QLineEdit()
        self.hk_window = QLineEdit()
        self.hk_panel = QLineEdit()
        self.hk_auto = QLineEdit()
        hk_form.addRow("区域截图提问", self.hk_snip)
        hk_form.addRow("当前窗口提问", self.hk_window)
        hk_form.addRow("显示/隐藏面板", self.hk_panel)
        hk_form.addRow("开关自动模式", self.hk_auto)
        layout.addWidget(hk_box)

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
        self.auto_interval.setValue(int(c["auto_interval_sec"]))
        self.max_side.setValue(int(c["max_image_side"]))
        hk = c["hotkeys"]
        self.hk_snip.setText(hk["snip"])
        self.hk_window.setText(hk["window"])
        self.hk_panel.setText(hk["toggle_panel"])
        self.hk_auto.setText(hk["toggle_auto"])
        self.prompt.setPlainText(c["system_prompt"])

    def _save(self):
        c = self.config
        c["base_url"] = self.base_url.text().strip()
        c["api_key"] = self.api_key.text().strip()
        c["model"] = self.model.currentText().strip()
        c["request_timeout_sec"] = self.timeout.value()
        c["use_vision"] = self.use_vision.isChecked()
        c["ocr_fallback"] = self.ocr_fallback.isChecked()
        c["auto_interval_sec"] = self.auto_interval.value()
        c["max_image_side"] = self.max_side.value()
        c["hotkeys"] = {
            "snip": self.hk_snip.text().strip(),
            "window": self.hk_window.text().strip(),
            "toggle_panel": self.hk_panel.text().strip(),
            "toggle_auto": self.hk_auto.text().strip(),
        }
        c["system_prompt"] = self.prompt.toPlainText().strip()
        c.save()
        self.accept()
