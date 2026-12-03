"""Core function regression: capture -> OCR -> answer, sessions, hotkeys,
capture-protection, click-through, transparency, and vision data-url."""
from __future__ import annotations

import base64
import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image
from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from screen_ask import capture, history, hotkeys, license, ocr, winproc
from screen_ask.ai import AIClient
from screen_ask.app import ScreenAskApp
from screen_ask.config import Config


def main() -> int:
    app = QApplication([])
    ok = True

    def chk(label, cond, extra=""):
        nonlocal ok
        ok = ok and bool(cond)
        print(f"  [{'PASS' if cond else 'FAIL'}] {label}" + (f"  {extra}" if extra else ""))

    # vision data-url carries a real decodable PNG
    url = capture.to_data_url(Image.new("RGB", (40, 30), (200, 30, 30)))
    prefix = "data:" + "image/png;" + "base64,"
    chk("vision data-url prefix", url.startswith(prefix))
    chk("vision payload decodes", base64.b64decode(url.split(",", 1)[1])[:4] == b"\x89PNG")

    # capture -> OCR -> focused text
    ocr.warmup()
    img = capture.grab_full()
    res = ocr.recognize(img)
    chk("ocr produces lines", len(res.lines) > 0, f"{len(res.lines)}")
    chk("focused text non-empty", bool(res.focused_text.strip()))

    # OCR -> model answer on a rendered exam page
    from tools.make_exam_page import main as make_exam
    make_exam()
    exam = Image.open(ROOT / "tools" / "web_shots" / "exam_choice.png")
    eres = ocr.recognize(exam)
    cfg = Config.load()
    client = AIClient(cfg["base_url"], cfg["api_key"], cfg["model"], 90)
    try:
        ans = client.ask_ocr("屏幕上是什么题？请直接作答。", cfg["system_prompt"], eres.focused_text)
        chk("exam answered", ("伯努利" in ans) or ("二项" in ans), ans[:40].replace("\n", " "))
    except Exception as exc:  # noqa: BLE001
        chk("exam answered", False, str(exc))

    # sessions: append / group / rename / restore
    sid = history.new_session_id()
    th = history.save_thumbnail(img, sid, 1)
    history.append(sid, "问题一", "回答一", thumb=th, turn=1)
    history.append(sid, "问题二", "回答二", thumb=th, turn=2)
    sess = [s for s in history.sessions() if s["session"] == sid]
    chk("session grouped 2 turns", sess and len(sess[0]["turns"]) == 2)
    history.rename_session(sid, "回归测试会话")
    chk("rename persists", history.sessions()[0]["title"] == "回归测试会话"
        or any(s["title"] == "回归测试会话" for s in history.sessions()))
    chk("load_session returns turns", len(history.load_session(sid)) == 2)

    # hotkeys round trip incl mouse
    for combo in ("ctrl+alt+a", "mouse4", "ctrl+mouse5", "alt+shift+f5"):
        p = hotkeys.parse_hotkey(combo)
        chk(f"hotkey {combo}", p is not None and hotkeys.describe(p) == combo)

    # panel: protection / click-through / transparency
    inst = ScreenAskApp(cfg)
    inst.start()
    panel = inst.panel
    panel.set_capture_protection(False)
    for _ in range(20):
        app.processEvents()
    hwnd = int(panel.winId())
    panel.set_capture_protection(True)
    chk("capture protection on", winproc.is_protected(hwnd))
    panel.set_capture_protection(False)
    chk("capture protection off", not winproc.is_protected(hwnd))
    panel.set_click_through(True)
    chk("click-through on", winproc.is_click_through(hwnd))
    panel.set_click_through(False)
    chk("click-through off", not winproc.is_click_through(hwnd))

    def body_alpha():
        q = panel.grab().toImage().convertToFormat(QImage.Format_RGBA8888)
        return q.pixelColor(200, 20).alpha()

    panel.set_opacity(0.9)
    for _ in range(15):
        app.processEvents()
    a9 = body_alpha()
    panel.set_opacity(0.0)
    for _ in range(15):
        app.processEvents()
    a0 = body_alpha()
    chk("opacity 0.9 opaque", a9 > 200, str(a9))
    chk("opacity 0 shell-less", a0 == 0, str(a0))

    print("ALL PASS" if ok else "SOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
