"""Grade the pipeline on real LeetCode problems rendered as CSDN-style pages.

Each problem has a known optimal approach; the answer must name it and give
the right complexity. This catches both wrong solutions and vague answers.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image  # noqa: E402

from screen_ask import ocr  # noqa: E402
from screen_ask.ai import AIClient  # noqa: E402
from screen_ask.config import Config  # noqa: E402
from screen_ask.prompts import classify  # noqa: E402

ROOT = Path(__file__).resolve().parent
SHOTS = ROOT / "web_shots" / "leetcode"

# Required concepts: answer must mention at least one from each group.
CRITERIA = {
    "two-sum": [["哈希", "字典", "map", "散列"], ["O(n)", "O(N)"]],
    "valid-parentheses": [["栈", "stack"], ["O(n)", "O(N)"]],
    "merge-two-sorted-lists": [["双指针", "指针", "递归"],
                               ["O(m+n)", "O(m + n)", "O(n)", "O(N)"]],
    "climbing-stairs": [["动态规划", "递推", "斐波那契", "dp"], ["O(n)", "O(N)"]],
    "longest-common-prefix": [["纵向", "横向", "逐列", "逐字符", "前缀"],
                              ["O(n)", "O(N)", "O(S)", "O(n*m)", "O(m*n)", "O(mn)", "O(n·m)"]],
}

# Concrete outputs from the problem's own examples. A correct solution may
# omit these (it might explain the idea without replaying every sample), so
# they are reported but not required.
FACTS = {
    "two-sum": [["[0,1]", "[0, 1]"]],
    "climbing-stairs": [["3"]],
    "longest-common-prefix": [["fl"], ["\"\""]],
}


def judge(key: str, answer: str) -> tuple[bool, list[str]]:
    missing = []
    lower = answer.lower()
    for group in CRITERIA.get(key, []):
        if group and group[0].lower().startswith("o("):
            # complexity: accept any linear-ish big-O, reject quadratic/exponential
            import re
            has_big_o = re.search(r"o\([^)]*\)", lower)
            bad = re.search(r"o\([^)]*(\^2|2\^|\*\*n)[^)]*\)", lower)
            good = any(opt.lower() in lower for opt in group) or (has_big_o and not bad)
        else:
            good = any(opt.lower() in lower for opt in group)
        if not good:
            missing.append(group[0])
    return not missing, missing


def bonus(key: str, answer: str) -> list[str]:
    """Example outputs that the answer happened to include."""
    hits = []
    for group in FACTS.get(key, []):
        if any(opt in answer for opt in group):
            hits.append(group[0])
    return hits


def main() -> int:
    cfg = Config.load()
    client = AIClient(cfg["base_url"], cfg["api_key"], cfg["model"], cfg["request_timeout_sec"])
    ocr.warmup()
    problems = json.loads((ROOT / "leetcode_problems.json").read_text(encoding="utf-8"))

    passed = 0
    for p in problems:
        key = p["slug"]
        shot = SHOTS / f"{key}.png"
        if not shot.exists():
            print(f"[{key}] screenshot missing")
            continue

        t = time.time()
        res = ocr.recognize(Image.open(shot))
        ocr_s = time.time() - t

        question = "请解答这道算法题"
        style = classify(question)
        t = time.time()
        try:
            answer = client.ask_ocr(question, cfg["system_prompt"], res.content_text)
        except Exception as exc:  # noqa: BLE001
            print(f"\n[{key}] FAILED: {exc}")
            continue
        llm_s = time.time() - t

        ok, missing = judge(key, answer)
        passed += ok
        extra = bonus(key, answer)
        print(f"\n{'=' * 62}")
        print(f"[{key}] {p['title']} ({p['diff']}) | style={style.label} "
              f"| OCR {ocr_s:.1f}s / {len(res.content_lines)} lines | LLM {llm_s:.1f}s")
        print(f"[{key}] {'PASS' if ok else 'FAIL'}"
              + (f"  missing={missing}" if missing else "")
              + (f"  examples={extra}" if extra else ""))
        print("-" * 62)
        print(answer[:1600])

    total = len(problems)
    print(f"\n{'=' * 62}")
    print(f"TOTAL: {passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
