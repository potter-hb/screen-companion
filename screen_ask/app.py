"""Application orchestration: capture -> ask -> floating answer, hotkeys, tray, auto mode."""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, QRect, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import capture, history, ocr
from .ai import AIClient, AIError
from .hotkeys import HotkeyManager
from .ui.overlay import AnswerPanel
from .ui.settings import SettingsDialog

DEFAULT_QUESTION = "屏幕上是什么题？请直接作答。"
AUTO_QUESTION = "请概括当前屏幕的主要内容，指出关键信息；如有代码或错误信息，请解释。"


class AskWorker(QThread):
    done = Signal(str)
    failed = Signal(str)
    stage = Signal(str)

    def __init__(self, client, question, system, image, use_vision, ocr_fallback, max_side):
        super().__init__()
        self.client = client
        self.question = question
        self.system = system
        self.image = image
        self.use_vision = use_vision
        self.ocr_fallback = ocr_fallback
        self.max_side = max_side
        self.prior_text = ""

    def run(self):
        try:
            from . import license
            ok, _info = license.status()
            if not ok:
                self.failed.emit("未激活或授权已过期，请重新激活")
                return
            if self.use_vision:
                self.stage.emit("正在发送截图给模型…")
                try:
                    text = self.client.ask(
                        self.question, self.system, image=self.image,
                        use_vision=True, max_image_side=self.max_side,
                    )
                except AIError:
                    if not (self.ocr_fallback and ocr.available()):
                        raise
                    text = self._ask_ocr()
            else:
                text = self._ask_ocr()
            self.done.emit(text)
        except AIError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"运行异常：{exc}")

    def _ask_ocr(self) -> str:
        if not ocr.available():
            raise AIError("当前模型不支持读图，且未安装本地 OCR（pip install rapidocr_onnxruntime）")
        self.stage.emit("正在识别屏幕文字…")
        result = ocr.recognize(self.image)
        if not result:
            raise AIError("本地 OCR 未识别到文字")
        text = result.focused_text or result.content_text or result.text
        if self.prior_text:
            text = (
                "【上一张截图的文字】\n" + self.prior_text
                + "\n\n【本次截图的文字】\n" + text
            )
        self.stage.emit(f"识别到 {len(result.content_lines)} 行，正在思考…")
        return self.client.ask_ocr(
            self.question, self.system, text,
        )


def _tray_icon() -> QIcon:
    from pathlib import Path

    # Prefer the character icon shipped next to the package.
    png = Path(__file__).resolve().parent.parent / "screen-companion.png"
    if png.exists():
        icon = QIcon(str(png))
        if not icon.isNull():
            return icon

    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(127, 178, 255))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(2, 2, 60, 60, 14, 14)
    p.setPen(QColor(11, 18, 32))
    f = p.font()
    f.setPointSize(34)
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignCenter, "?")
    p.end()
    return QIcon(pm)


class ScreenAskApp(QObject):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self.client = self._make_client()
        self._last_image = None
        self._last_hash = None
        self._worker = None
        self._busy = False
        self._auto_on = False
        self._current_question = ""
        self._current_prior = ""
        self._session_id = history.new_session_id()
        self._turn_no = 0
        self._current_turns: list[dict] = []

        self.panel = AnswerPanel(
            config["panel_opacity"],
            config.get("font_family", ""),
            int(config.get("font_size", 12)),
        )
        from pathlib import Path

        app_png = Path(__file__).resolve().parent.parent / "screen-companion.png"
        if app_png.exists():
            self.panel.setWindowIcon(QIcon(str(app_png)))
        self.panel.set_capture_protection(bool(config.get("protect_from_capture", True)))
        self.panel.set_click_through(bool(config.get("click_through", False)))
        self.panel.follow_up.connect(self.on_follow_up)
        self.panel.settings_clicked.connect(self.open_settings)
        self.panel.hide_clicked.connect(self.panel.hide)
        self.panel.history_clicked.connect(self.open_history)
        self.panel.capture_clicked.connect(self.do_snip)
        self.panel.analyze_clicked.connect(self.do_analyze_error)
        self.panel.append_capture_clicked.connect(self.do_append_capture)
        self.panel.new_session_clicked.connect(self.new_session)

        self.hotkeys = HotkeyManager()
        self.auto_timer = QTimer(self)
        self.auto_timer.timeout.connect(self.auto_tick)
        self._stage_text = ""
        self._stage_started = 0.0
        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(1000)
        self._elapsed_timer.timeout.connect(self._tick_elapsed)
        self._license_timer = QTimer(self)
        self._license_timer.setInterval(60_000)
        self._license_timer.timeout.connect(self._recheck_license)

        self._build_tray()

    def start(self):
        ocr.warmup()
        self.register_hotkeys()
        self._license_timer.start()
        if bool(self.config.get("auto_on", False)) and not self._auto_on:
            self.toggle_auto()
        self.panel.set_status(
            f"全屏识别 {self.config['hotkeys']['snip']} · "
            f"隐藏 {self.config['hotkeys']['toggle_panel']}"
        )
        self.panel.show()
        self.tray.show()

    def _make_client(self) -> AIClient:
        return AIClient(
            self.config["base_url"], self.config["api_key"],
            self.config["model"], self.config["request_timeout_sec"],
        )

    def register_hotkeys(self):
        self.hotkeys.unregister_all()
        hk = self.config["hotkeys"]
        mapping = {
            "snip": self.do_snip,
            "toggle_panel": self.toggle_panel,
            "focus_input": self.panel.focus_input,
            "toggle_auto": self.toggle_auto,
        }
        self.panel.set_hotkeys(hk)
        failed = [
            hk[k] for k, fn in mapping.items()
            if not self.hotkeys.register(hk[k], fn, k)
        ]
        if failed:
            detail = "，".join(failed)
            clash = self.hotkeys.conflicts()
            if clash:
                detail += "；冲突：" + "；".join(clash)
            self.panel.set_status("部分快捷键注册失败（可能被占用）：" + detail)

    def _build_tray(self):
        self.tray = QSystemTrayIcon(_tray_icon(), self)
        menu = QMenu()
        act_snip = QAction("全屏识别", self)
        act_snip.triggered.connect(self.do_snip)
        self.act_auto = QAction("自动识别模式", self)
        self.act_auto.setCheckable(True)
        self.act_auto.triggered.connect(self.toggle_auto)
        act_panel = QAction("显示/隐藏面板", self)
        act_panel.triggered.connect(self.toggle_panel)
        act_history = QAction("会话记录", self)
        act_history.triggered.connect(self.open_history)
        act_new = QAction("新会话", self)
        act_new.triggered.connect(self.new_session)
        act_settings = QAction("设置", self)
        act_settings.triggered.connect(self.open_settings)
        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self.quit)
        for a in (act_snip, act_new, self.act_auto, act_panel, act_history, act_settings, act_quit):
            menu.addAction(a)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("ScreenCompanion AI 陪伴助手")
        self.tray.activated.connect(
            lambda reason: self.toggle_panel() if reason == QSystemTrayIcon.DoubleClick else None
        )

    def do_snip(self):
        """Capture the whole screen and answer about it. No region selection."""
        if not self._ensure_licensed():
            return
        self.panel.hide()  # keep the panel itself out of the capture
        QApplication.processEvents()
        img = capture.grab_full()
        self.panel.show()
        self.panel.raise_()
        self.ask_image(img, DEFAULT_QUESTION)

    def ask_image(self, img, question, prior_text: str = ""):
        if self._busy:
            self.panel.set_status("上一个问题还在回答中…")
            return
        self._last_image = img
        self._current_question = question
        self._current_prior = prior_text
        self._busy = True
        self.panel.set_answer("")
        self.panel.set_status(f"已截屏 {img.width}×{img.height}，正在识别…")
        self.panel.show()
        self.panel.raise_()
        self._worker = AskWorker(
            self.client, question, self.config["system_prompt"], img,
            bool(self.config["use_vision"]), bool(self.config["ocr_fallback"]),
            int(self.config["max_image_side"]),
        )
        self._worker.prior_text = prior_text
        self._worker.stage.connect(self._on_stage)
        self._worker.done.connect(self.on_done)
        self._worker.failed.connect(self.on_error)
        self._worker.start()
        self._stage_text = "正在准备…"
        self._stage_started = time.time()
        self._elapsed_timer.start()

    def _on_stage(self, text: str):
        self._stage_text = text
        self.panel.set_status(text)

    def _tick_elapsed(self):
        if self._busy and self._stage_text:
            secs = int(time.time() - self._stage_started)
            self.panel.set_status(f"{self._stage_text}（{secs}s）")

    def _ensure_licensed(self) -> bool:
        from . import license
        from .ui.activate import ActivateDialog

        ok, _info = license.status()
        if ok:
            return True
        dlg = ActivateDialog(self.panel)
        if dlg.exec():
            return True
        self.panel.hide()
        return False

    def _recheck_license(self):
        from . import license

        ok, _info = license.status()
        if not ok:
            self.panel.hide()
            self.panel.set_status("授权失效，请重新激活")

    def on_follow_up(self, text):
        if self._last_image is None:
            self.panel.set_status("先截取一张屏幕，再追问")
            return
        self.ask_image(self._last_image, text)

    def do_append_capture(self):
        """Take another screenshot and ask about it in the same session.

        Used when the first shot cut the problem off: the new capture is added
        as a new turn instead of replacing what is on screen.
        """
        if not self._ensure_licensed():
            return
        prior = ""
        if self._current_turns:
            prev = self._current_turns[-1]
            try:
                if prev.get("image") is not None:
                    res = ocr.recognize(prev["image"])
                    prior = res.focused_text or res.content_text or res.text
            except Exception:
                prior = ""
        self.panel.hide()
        QApplication.processEvents()
        img = capture.grab_full()
        self.panel.show()
        self.panel.raise_()
        self.ask_image(
            img,
            "这是补充的第二张截图，请结合上一张一起分析",
            prior_text=prior,
        )

    def do_analyze_error(self):
        """Re-capture and analyse whatever error is on screen right now."""
        if not self._ensure_licensed():
            return
        self.panel.hide()
        QApplication.processEvents()
        img = capture.grab_full()
        self.panel.show()
        self.panel.raise_()
        self.ask_image(
            img,
            "屏幕上有报错或异常，请分析报错原因并给出修复步骤",
        )

    def on_done(self, text):
        self._busy = False
        self._elapsed_timer.stop()
        self.panel.set_origin("")
        self._turn_no += 1
        thumb = history.save_thumbnail(self._last_image, self._session_id, self._turn_no)
        history.append(self._session_id, self._current_question, text,
                       thumb=thumb, turn=self._turn_no)
        self.panel.add_turn(self._current_question, text, thumb, self._last_image)
        self._current_turns.append({
            "question": self._current_question, "answer": text,
            "thumb": thumb, "image": self._last_image,
        })
        self._current_prior = ""
        self.panel.set_status("完成")

    def on_error(self, msg):
        self._busy = False
        self._elapsed_timer.stop()
        self.panel.set_answer(f"**出错了**\n\n{msg}")
        self.panel.set_status("出错")

    def auto_tick(self):
        if self._busy:
            return
        img = capture.grab_full()
        h = capture.average_hash(img)
        if self._last_hash is not None and capture.hamming(h, self._last_hash) < 3:
            return
        self._last_hash = h
        self.ask_image(img, AUTO_QUESTION)

    def toggle_auto(self):
        self._auto_on = not self._auto_on
        self.act_auto.setChecked(self._auto_on)
        if self._auto_on:
            self._last_hash = None
            self.auto_timer.start(int(self.config["auto_interval_sec"]) * 1000)
            self.panel.set_status(f"自动模式已开启（每 {self.config['auto_interval_sec']} 秒）")
        else:
            self.auto_timer.stop()
            self.panel.set_status("自动模式已关闭")

    def toggle_panel(self):
        if self.panel.isVisible():
            self.panel.hide()
        else:
            self.panel.show()
            self.panel.raise_()

    def new_session(self):
        """Start a fresh conversation; previous turns stay in the history."""
        if self._busy:
            self.panel.set_status("上一个问题还在回答中…")
            return
        self._session_id = history.new_session_id()
        self._turn_no = 0
        self._current_turns = []
        self._last_image = None
        self.panel.clear_turns()
        self.panel.set_status("已开启新会话")
        self.panel.show()
        self.panel.raise_()

    def open_history(self):
        from .ui.history import SessionDialog

        dlg = SessionDialog(self.panel)
        if dlg.exec() and dlg.chosen:
            self._session_id = dlg.chosen[0].get("session") or history.new_session_id()
            self._turn_no = 0
            self._current_turns = []
            self.panel.clear_turns()
            stamp = dlg.chosen[0].get("time", "")
            for t in dlg.chosen:
                self._turn_no += 1
                self.panel.add_turn(t.get("question", ""), t.get("answer", ""),
                                    t.get("thumb", ""), None)
            self.panel.set_origin("历史会话", stamp)
            self.panel.show()
            self.panel.raise_()
            self.panel.force_top()
            self.panel.set_status("已载入历史会话")

    def open_settings(self):
        dlg = SettingsDialog(self.config, self.panel)
        if dlg.exec():
            self.client = self._make_client()
            self.register_hotkeys()
            self.panel.set_opacity(self.config["panel_opacity"])
            self.panel.set_font(
                self.config.get("font_family", ""),
                int(self.config.get("font_size", 12)),
            )
            self.panel.set_capture_protection(bool(self.config.get("protect_from_capture", True)))
            self.panel.set_click_through(bool(self.config.get("click_through", False)))
            desired = bool(self.config.get("auto_on", False))
            if desired != self._auto_on:
                self.toggle_auto()
            if self._auto_on:
                self.auto_timer.start(int(self.config["auto_interval_sec"]) * 1000)
            self.panel.set_status("设置已保存")

    def quit(self):
        self.config["panel_opacity"] = self.panel.opacity()
        self.config.save()
        self.hotkeys.unregister_all()
        QApplication.quit()
