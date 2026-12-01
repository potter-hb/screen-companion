"""Check that the configured prompt restates and solves a sample question."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from screen_ask.ai import AIClient  # noqa: E402
from screen_ask.config import Config  # noqa: E402


def main() -> int:
    c = Config.load()
    client = AIClient(c["base_url"], c["api_key"], c["model"], 90)
    question = "已知函数 f(x) = x*x - 2*x - 3，求 f(x) 的最小值。"
    print(client.ask("请回答屏幕中的题目。", c["system_prompt"], ocr_text=question, use_vision=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
