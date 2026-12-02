"""Render a nowcoder-style exam page to test centre-weighted OCR.

Most of the frame is browser chrome and exam UI. Only the question block in
the middle matters, which is what focused_text is meant to recover.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "web_shots"
FONTS = [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"]


def font(size: int, bold: bool = False):
    for p in (FONTS[1:] if bold else FONTS[:1]) + FONTS:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    W, H = 1600, 1000
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)

    # browser chrome
    d.rectangle([0, 0, W, 40], fill="#dee1e6")
    for i, t in enumerate(["客户服务系统", "nginx安装配置-搜索", "中软融鑫大模型API中转站",
                           "新标签页", "牛客网-找工作神器"]):
        d.text((20 + i * 300, 12), t, font=font(13), fill="#333")
    d.rectangle([0, 40, W, 78], fill="#f1f3f4")
    d.text((20, 52), "nowcoder.com/exam/test/101977206/detail", font=font(13), fill="#555")

    # site nav
    d.rectangle([0, 78, W, 130], fill="#ffffff")
    for i, t in enumerate(["首页", "题库", "面试", "简历", "求职", "学习", "竞赛"]):
        d.text((30 + i * 90, 95), t, font=font(16), fill="#222")

    # exam header
    d.rectangle([0, 130, W, 190], fill="#fafafa")
    d.text((40, 150), "< 退出答题", font=font(15), fill="#2b6cb0")
    d.text((220, 148), "2025年秋招-华为-9月3号AI岗", font=font(19, True), fill="#111")
    d.text((W - 300, 150), "交卷    00:12:34", font=font(15), fill="#c53030")

    # question block, centred
    qx, qy, qw = 420, 260, 760
    d.rounded_rectangle([qx - 20, qy - 20, qx + qw + 20, qy + 420],
                        radius=8, fill="#ffffff", outline="#e2e8f0")
    d.text((qx, qy), "单选题", font=font(15, True), fill="#2b6cb0")
    d.text((qx, qy + 40),
           "某工厂产品的次品率为 0.1，随机抽取 10 件，",
           font=font(19), fill="#111")
    d.text((qx, qy + 74),
           "恰好有 2 件次品的概率服从什么分布？",
           font=font(19), fill="#111")
    for i, opt in enumerate(["伯努利分布", "均匀分布", "泊松分布", "正态分布"]):
        d.text((qx + 20, qy + 140 + i * 46),
               f"{'ABCD'[i]}. {opt}", font=font(18), fill="#222")

    # right sidebar
    d.rectangle([W - 320, 200, W - 20, 900], fill="#f7fafc", outline="#e2e8f0")
    d.text((W - 290, 225), "答题卡", font=font(16, True), fill="#222")
    for r in range(11):
        for c in range(2):
            n = r * 2 + c + 1
            if n > 22:
                break
            d.rectangle([W - 290 + c * 60, 270 + r * 44,
                         W - 250 + c * 60, 310 + r * 44],
                        fill="#edf2f7")
            d.text((W - 278 + c * 60, 280 + r * 44), str(n), font=font(13), fill="#444")

    path = OUT / "exam_choice.png"
    img.save(path)
    print(f"wrote {path} ({img.size})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
