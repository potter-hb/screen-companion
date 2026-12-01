"""Render real LeetCode problems as CSDN-style blog pages for grading.

CSDN itself sits behind a JS challenge, so the same problems are pulled from
LeetCode CN and rendered in the layout a CSDN solution post uses.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "web_shots" / "leetcode"

FONTS = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]
MONO = [r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\cour.ttf"]


def font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    paths = MONO if mono else (FONTS[1:2] + FONTS[0:1] if bold else FONTS)
    for path in paths:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, width: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        para = para.rstrip()
        if not para:
            lines.append("")
            continue
        cur = ""
        for ch in para:
            if draw.textlength(cur + ch, font=fnt) > width and cur:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
        lines.append(cur)
    return lines


def render(problem: dict) -> Image.Image:
    W, H = 1400, 1200
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, W, 56], fill="#222222")
    d.text((32, 16), "CSDN 博客 · 算法题解", font=font(20), fill="#ffffff")

    y = 92
    d.text((40, y), f"{problem['id']}. {problem['title']}",
           font=font(34, bold=True), fill="#1a1a1a")
    y += 56

    tag_color = {"Easy": "#2e7d32", "Medium": "#ef6c00", "Hard": "#c62828"}.get(
        problem["diff"], "#555555")
    label = {"Easy": "简单", "Medium": "中等", "Hard": "困难"}.get(problem["diff"], problem["diff"])
    d.rounded_rectangle([40, y, 40 + 92, y + 32], radius=6, fill=tag_color)
    d.text((56, y + 5), label, font=font(17), fill="#ffffff")
    y += 60

    in_code = False
    for line in problem["content"].split("\n"):
        stripped = line.strip()
        if stripped.startswith("示例") or stripped.startswith("提示") or stripped.startswith("进阶"):
            in_code = False
            y += 10
            d.text((40, y), stripped, font=font(24, bold=True), fill="#1a1a1a")
            y += 42
            continue
        if stripped.startswith(("输入：", "输出：", "解释：")) or (
            stripped and stripped[0].isdigit() and ("<=" in stripped or "<" in stripped)
        ):
            in_code = True

        # Code lines still contain Chinese labels ("输入："), so keep a CJK
        # font; Consolas alone renders those as boxes.
        fnt = font(20)
        for piece in wrap(d, stripped, fnt, W - 120):
            if in_code:
                d.rectangle([46, y - 2, 46 + d.textlength(piece, font=fnt) + 16, y + 30],
                            fill="#f5f5f5")
            d.text((54 if in_code else 40, y), piece, font=fnt,
                   fill="#333333" if in_code else "#1a1a1a")
            y += 34
        y += 6
        if y > H - 60:
            break
    return img


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    problems = json.loads((ROOT / "leetcode_problems.json").read_text(encoding="utf-8"))
    for p in problems:
        img = render(p)
        path = OUT / f"{p['slug']}.png"
        img.save(path)
        print(f"wrote {path.name} ({img.size})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
