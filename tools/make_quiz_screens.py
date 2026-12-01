"""Render quiz-style pages to PNG so the OCR + answer pipeline can be graded.

Each page carries questions with known answers, so a run can be scored
objectively instead of eyeballed.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent / "quiz_shots"
WEB_OUT = Path(__file__).parent / "web_shots"

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

WEB_PAGES = {
    "example": "https://example.com",
    "httpbin": "https://httpbin.org/html",
}

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]
MONO_CANDIDATES = [
    r"C:\Windows\Fonts\consola.ttf",
    r"C:\Windows\Fonts\cour.ttf",
]


def font(size: int, mono: bool = False) -> ImageFont.FreeTypeFont:
    for path in (MONO_CANDIDATES if mono else FONT_CANDIDATES):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, width: int) -> list[str]:
    """Greedy wrap that keeps CJK and Latin words intact."""
    lines: list[str] = []
    for para in text.split("\n"):
        if not para:
            lines.append("")
            continue
        cur = ""
        for ch in para:
            trial = cur + ch
            if draw.textlength(trial, font=fnt) > width and cur:
                lines.append(cur)
                cur = ch
            else:
                cur = trial
        lines.append(cur)
    return lines


def page(title: str, blocks: list[tuple[str, bool, int]]) -> Image.Image:
    W, H = 1400, 1000
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 64], fill="#1f2937")
    d.text((32, 18), title, font=font(24), fill="#ffffff")
    y = 96
    for text, mono, size in blocks:
        fnt = font(size, mono)
        for line in wrap(d, text, fnt, W - 96):
            d.text((48, y), line, font=fnt, fill="#111827")
            y += int(size * 1.75)
        y += 14
    return img


PAGES: dict[str, tuple[str, list[tuple[str, bool, int]]]] = {
    "math": ("在线练习 · 数学", [
        ("1. 解方程：2x + 6 = 20，求 x 的值。", False, 24),
        ("2. 一个长方形的长是 12 厘米，宽是 8 厘米，求它的面积。", False, 24),
        ("3. 计算：15 的 40% 是多少？", False, 24),
        ("4. 若 f(x) = x^2 - 4x + 3，求 f(x) 的最小值。", False, 24),
    ]),
    "english": ("Online Exercise · English", [
        ("Choose the correct answer.", False, 24),
        ("1. She ___ to school every day.  (go / goes / going)", False, 24),
        ("2. I have lived here ___ 2015.  (for / since / ago)", False, 24),
        ("3. The book is ___ the table.  (in / on / at)", False, 24),
    ]),
    "code": ("在线练习 · 编程", [
        ("阅读下面的 Python 代码，回答问题。", False, 22),
        ("def f(n):", True, 22),
        ("    if n <= 1:", True, 22),
        ("        return n", True, 22),
        ("    return f(n - 1) + f(n - 2)", True, 22),
        ("print(f(6))", True, 22),
        ("问题：输出是什么？这段代码的时间复杂度是多少？", False, 24),
    ]),
    "chemistry": ("在线练习 · 化学", [
        ("1. 水的化学式是什么？", False, 24),
        ("2. 2H2 + O2 点燃后生成什么？写出配平的化学方程式。", False, 24),
        ("3. 二氧化碳的相对分子质量是多少？（H=1, C=12, O=16）", False, 24),
    ]),
    "reading": ("Reading Comprehension", [
        ("Read the passage, then answer the questions.", False, 22),
        ("The Print Shop opened in 1987 on Elm Street. It started as a single", False, 22),
        ("counter selling photocopies. By 1995 the shop had twelve employees", False, 22),
        ("and three branches across the city. In 2003 the owner, Maria Chen,", False, 22),
        ("sold the business to a larger chain but stayed on as manager until", False, 22),
        ("2009. The original Elm Street store closed in 2015.", False, 22),
        ("1. In what year did The Print Shop open?", False, 24),
        ("2. Who owned the shop in 2003?", False, 24),
        ("3. How many branches did it have by 1995?", False, 24),
    ]),
}

EXPECTED = {
    "math": ["x = 7", "96", "6", "最小值 -1"],
    "english": ["goes", "since", "on"],
    "code": ["8", "指数级 / O(2^n)"],
    "chemistry": ["H2O", "2H2O", "44"],
    "reading": ["1987", "Maria Chen", "three / 3"],
}


def main() -> int:
    OUT.mkdir(exist_ok=True)
    for key, (title, blocks) in PAGES.items():
        img = page(title, blocks)
        path = OUT / f"{key}.png"
        img.save(path)
        print(f"wrote {path} ({img.size})")

    edge = next((p for p in EDGE_CANDIDATES if Path(p).exists()), None)
    if edge:
        WEB_OUT.mkdir(exist_ok=True)
        for key, url in WEB_PAGES.items():
            shot = WEB_OUT / f"{key}.png"
            subprocess.run(
                [edge, "--headless", "--disable-gpu", "--no-sandbox",
                 f"--user-data-dir={WEB_OUT / '_profile'}",
                 "--hide-scrollbars", "--window-size=1400,1000",
                 f"--screenshot={shot}", url],
                capture_output=True, timeout=60,
            )
            print(f"{'wrote' if shot.exists() else 'FAILED'} {shot}")
    else:
        print("no Chromium browser found; skipped real-web screenshots")

    print()
    print("expected answers:")
    for key, answers in EXPECTED.items():
        print(f"  {key}: {answers}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
