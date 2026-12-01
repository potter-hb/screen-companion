"""Diagnostic: check which configured gateway models accept image input.

Run:  .venv\\Scripts\\python.exe tools\\probe_vision.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageDraw  # noqa: E402

from screen_ask.ai import AIClient, AIError  # noqa: E402
from screen_ask.config import Config  # noqa: E402

MODELS = [
    "qwen4-max", "deepseek-v4-pro", "deepseek-v4.1-flash",
    "glm-5.3-flash", "glm-5.4", "kimi-k3.1-pro",
]


def main() -> int:
    cfg = Config.load()
    img = Image.new("RGB", (240, 90), "white")
    d = ImageDraw.Draw(img)
    d.text((12, 30), "SCREENASK 123", fill="black")
    for model in MODELS:
        client = AIClient(cfg["base_url"], cfg["api_key"], model, 60)
        try:
            text = client.ask(
                "图片里写了什么文字？只回答文字本身。", cfg["system_prompt"],
                image=img, use_vision=True, max_image_side=640,
            )
            print(f"[OK]   {model}: {text[:80]!r}")
        except AIError as exc:
            print(f"[FAIL] {model}: {str(exc)[:120]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
