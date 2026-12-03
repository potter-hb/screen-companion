"""Run the whole regression suite and print a pass/fail summary.

  .venv\\Scripts\\python.exe tools\\run_all_tests.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = str(ROOT / ".venv" / "Scripts" / "python.exe")

TESTS = [
    ("防捕获 API", "tools/probe_affinity.py"),
    ("面板防捕获", "tools/test_panel_protection.py"),
    ("防捕获验收", "tools/accept_capture_protection.py"),
    ("交互不阻塞", "tools/test_panel_interaction.py"),
    ("授权/防泄露", "tools/test_license.py"),
    ("核心链路", "tools/test_core_pipeline.py"),
    ("题目判分", "tools/grade_quiz.py"),
    ("算法题判分", "tools/grade_leetcode.py"),
]


def main() -> int:
    results = []
    for name, rel in TESTS:
        print(f"\n===== {name} ({rel}) =====", flush=True)
        r = subprocess.run([PY, str(ROOT / rel)], cwd=str(ROOT))
        good = r.returncode == 0
        retried = False
        if not good:
            # LLM wording / live-desktop capture can flake; retry once.
            print(f"  (retry {name})", flush=True)
            r2 = subprocess.run([PY, str(ROOT / rel)], cwd=str(ROOT))
            good = r2.returncode == 0
            retried = True
        results.append((name + (" (retry)" if retried else ""), good))
    print("\n===== SUMMARY =====")
    for name, good in results:
        print(f"  [{'PASS' if good else 'FAIL'}] {name}")
    failed = [n for n, g in results if not g]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
