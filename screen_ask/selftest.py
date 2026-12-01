"""Headless end-to-end check: capture the screen and ask the configured model."""
from __future__ import annotations

from . import capture, ocr
from .ai import AIClient, AIError
from .config import Config


def run() -> int:
    cfg = Config.load()
    print("model:", cfg["model"])
    print("base_url:", cfg["base_url"])
    img = capture.grab_active_window() or capture.grab_full()
    print("captured size:", img.size, "| local OCR available:", ocr.available())
    client = AIClient(
        cfg["base_url"], cfg["api_key"], cfg["model"], cfg["request_timeout_sec"]
    )
    if cfg["use_vision"]:
        try:
            text = client.ask(
                "请用一句话描述这张截图的内容。", cfg["system_prompt"],
                image=img, use_vision=True, max_image_side=int(cfg["max_image_side"]),
            )
            print("VISION OK:")
            print(text)
            return 0
        except AIError as exc:
            print("VISION FAIL:", exc)
    if not ocr.available():
        print("OCR unavailable; cannot continue")
        return 1
    result = ocr.recognize(img)
    if not result:
        print("OCR returned no text")
        return 1
    print(f"OCR lines: {len(result.lines)} | content lines: {len(result.content_lines)}")
    text = client.ask_ocr(
        "请用一句话描述这些文字。", cfg["system_prompt"], result.content_text,
    )
    print("OCR OK:")
    print(text)
    return 0
