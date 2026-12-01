"""Run the full OCR -> classify -> answer pipeline on quiz pages and grade it.

Answers are known in advance, so correctness is checked mechanically rather
than by reading the output and nodding.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image  # noqa: E402

from screen_ask import ocr  # noqa: E402
from screen_ask.ai import AIClient  # noqa: E402
from screen_ask.config import Config  # noqa: E402
from screen_ask.prompts import classify  # noqa: E402
from tools.make_quiz_screens import EXPECTED  # noqa: E402

SHOTS = Path(__file__).parent / "quiz_shots"
WEB_SHOTS = Path(__file__).parent / "web_shots"

QUESTIONS = {
    "math": "请回答屏幕上的题目",
    "english": "请回答屏幕上的题目",
    "code": "解释这段代码",
    "chemistry": "请回答屏幕上的题目",
    "reading": "请回答屏幕上的题目",
}


def grade(key: str, answer: str) -> tuple[int, int, list[str]]:
    """Return (hits, total, missing) using tolerant substring matching."""
    missing = []
    for want in EXPECTED[key]:
        if want in answer:
            continue
        # Accept alternative spellings for the same fact.
        aliases = {
            "x = 7": ["x=7", "x = 7", "x＝7", "7"],
            "96": ["96", "96平方厘米", "96 cm"],
            "6": ["6"],
            "最小值 -1": ["-1", "−1"],
            "goes": ["goes"],
            "since": ["since"],
            "on": ["on"],
            "8": ["8"],
            "指数级 / O(2^n)": ["O(2^n)", "O(2**n)", "指数"],
            "H2O": ["H₂O", "H2O"],
            "2H2O": ["2H₂O", "2H2O", "2H_2O", "2H_{2}O", "2H 2 O"],
            "44": ["44"],
            "1987": ["1987"],
            "Maria Chen": ["Maria Chen", "Maria"],
            "three / 3": ["three", "3"],
        }[want]
        if not any(a in answer for a in aliases):
            missing.append(want)
    return len(EXPECTED[key]) - len(missing), len(EXPECTED[key]), missing


def main() -> int:
    cfg = Config.load()
    client = AIClient(cfg["base_url"], cfg["api_key"], cfg["model"], cfg["request_timeout_sec"])
    ocr.warmup()
    total_hit = total_all = 0

    for key in ("math", "english", "code", "chemistry", "reading"):
        img = Image.open(SHOTS / f"{key}.png")
        t = time.time()
        res = ocr.recognize(img)
        ocr_s = time.time() - t

        q = QUESTIONS[key]
        style = classify(q)
        t = time.time()
        try:
            answer = client.ask_ocr(q, cfg["system_prompt"], res.content_text)
        except Exception as exc:  # noqa: BLE001
            print(f"\n[{key}] FAILED: {exc}")
            total_all += len(EXPECTED[key])
            continue
        llm_s = time.time() - t

        hit, tot, missing = grade(key, answer)
        total_hit += hit
        total_all += tot

        print(f"\n{'=' * 62}")
        print(f"[{key}] style={style.label} | OCR {ocr_s:.1f}s ({len(res.content_lines)} lines)"
              f" | LLM {llm_s:.1f}s")
        print(f"[{key}] score {hit}/{tot}" + (f"  missing={missing}" if missing else ""))
        print("-" * 62)
        print(answer)

    print("\n" + "=" * 62)
    pct = 100.0 * total_hit / total_all if total_all else 0.0
    print(f"TOTAL: {total_hit}/{total_all} correct ({pct:.0f}%)")

    web_ok = grade_real_web(client, cfg)
    return 0 if (total_hit == total_all and web_ok) else 1


def grade_real_web(client: AIClient, cfg) -> bool:
    """Real browser-rendered pages: check facts land and garbage is flagged."""
    cases = [
        ("httpbin", "总结一下这段文字",
         ["铁匠", "酒"], ["乱码", "错乱", "缺失", "截断"]),
        ("example", "总结一下这段文字",
         ["域名", "示例"], ["乱码", "错乱"]),
    ]
    ok = True
    for key, question, facts, honesty in cases:
        path = WEB_SHOTS / f"{key}.png"
        if not path.exists():
            print(f"[{key}] screenshot missing; skipped")
            ok = False
            continue
        res = ocr.recognize(Image.open(path))
        answer = client.ask_ocr(question, cfg["system_prompt"], res.content_text)
        found = [f for f in facts if f in answer]
        flagged = any(h in answer for h in honesty)
        passed = len(found) == len(facts) and flagged
        ok = ok and passed
        print(f"[{key}] {'PASS' if passed else 'FAIL'}  "
              f"facts {len(found)}/{len(facts)} {found}  "
              f"ocr-garbage-flagged={flagged}")
    return ok


if __name__ == "__main__":
    sys.exit(main())
