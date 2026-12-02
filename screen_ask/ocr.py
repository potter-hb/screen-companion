"""Local OCR (RapidOCR) with line reconstruction and noise filtering.

RapidOCR returns text fragments in an arbitrary order. Real screenshots need
fragments merged into visual lines, sorted top-to-bottom, and low-confidence
single characters dropped, otherwise the model receives scrambled input.
"""
from __future__ import annotations

import threading
import re
from dataclasses import dataclass

_engine = None
_available: bool | None = None

MIN_CONFIDENCE = 0.50
MIN_LINE_CHARS = 2

# OCR sometimes preserves real Unicode subscripts. Chemistry and algebra rely
# on them, so normalise "H₂O" to "H2O" for the model. A box glyph ("口") is left
# alone: it is ambiguous and also appears in ordinary Chinese words like 人口.
SUBSCRIPT_MAP = {
    "₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4",
    "₅": "5", "₆": "6", "₇": "7", "₈": "8", "₉": "9",
}
SUBSCRIPT_RE = re.compile(r"(?<=[A-Za-z])\s*([₀-₉])")


def _fix_subscripts(text: str) -> str:
    """Turn '2H口' into '2H2' and 'H₂O' into 'H2O'."""

    def repl(match: re.Match) -> str:
        glyph = match.group(1)
        return SUBSCRIPT_MAP.get(glyph, "")

    return SUBSCRIPT_RE.sub(repl, text)

# Chrome and app-shell vocabulary that carries no information about the
# user's actual task. Lines matching these are demoted when the surrounding
# content is dense enough to stand on its own.
UI_NOISE = {
    "新对话", "新聊天", "新任务", "工作台", "定时任务", "插件", "技能",
    "伙伴", "资料库", "更多", "设置", "帮助", "文件", "编辑", "视图",
    "登录", "注册", "首页", "搜索", "展开", "收起", "复制", "分享",
    "上一页", "下一页", "返回", "关闭", "确定", "取消", "保存",
    "工程", "会话", "工具", "配置", "对象", "窗口", "导航", "浏览器",
    "最近对象", "回收站", "所有用户", "输出统计表", "输入搜索文档",
    "另存为", "新建实例", "全部保存", "全部关闭", "重新打开", "打印",
}


@dataclass
class OcrLine:
    text: str
    confidence: float
    top: int
    left: int
    height: int


@dataclass
class OcrResult:
    lines: list[OcrLine]
    text: str
    width: int = 0
    height: int = 0

    def __bool__(self) -> bool:
        return bool(self.lines)

    @property
    def content_lines(self) -> list[OcrLine]:
        """Lines that carry task content rather than application chrome."""
        kept = [ln for ln in self.lines if not _is_chrome(ln.text)]
        return kept

    @property
    def content_text(self) -> str:
        lines = self.content_lines
        # Nothing survived filtering: the screen is pure UI chrome. Fall back
        # to the raw lines so the model still has something to reason about.
        return "\n".join(ln.text for ln in (lines or self.lines))

    @property
    def focused_text(self) -> str:
        """Lines weighted toward the middle of the frame, top chrome dropped.

        A full-screen capture is mostly browser chrome, toolbars and sidebars.
        Scoring each line by how close it sits to the centre keeps the actual
        subject (a question, an error, a document) and drops the rest.
        """
        lines = self.content_lines or list(self.lines)
        if not lines:
            return ""
        if not self.width or not self.height:
            return "\n".join(ln.text for ln in lines)

        cx, cy = self.width / 2.0, self.height / 2.0
        scored = []
        for ln in lines:
            lx = ln.left
            ly = ln.top + ln.height / 2.0
            # distance from centre, normalised to 0..1
            dx = abs(lx - cx) / (self.width / 2.0)
            dy = abs(ly - cy) / (self.height / 2.0)
            dist = min(1.0, (dx * dx + dy * dy) ** 0.5 / 1.414)
            # longer lines are usually the real content, not labels
            length_bonus = min(0.35, len(ln.text) / 120.0)
            score = (1.0 - dist) + length_bonus
            scored.append((score, ln))

        scored.sort(key=lambda p: p[0], reverse=True)
        keep = max(4, int(len(scored) * 0.55))
        kept = {id(ln) for _, ln in scored[:keep]}
        ordered = [ln for ln in lines if id(ln) in kept]
        # Strip bare numbering that leaked in from sidebars (答题卡 1-22).
        cleaned = [_strip_trailing_numbers(ln.text) for ln in ordered]
        cleaned = [t for t in cleaned if t.strip() and not _is_bare_numbers(t)]
        return "\n".join(cleaned)


_TRAILING_NUMS = re.compile(r"(?:\s+\d{1,2})+$")


def _strip_trailing_numbers(text: str) -> str:
    """'B.均匀分布  10' -> 'B.均匀分布'."""
    if _TRAILING_NUMS.search(text) and len(text) > 8:
        return _TRAILING_NUMS.sub("", text).rstrip()
    return text


def _is_bare_numbers(text: str) -> bool:
    """True for lines that are only digits and separators."""
    return bool(re.fullmatch(r"[\d\s,，、.]+", text.strip()))

def _is_chrome(text: str) -> bool:
    cleaned = text.strip(" :：·|丨-—")
    if not cleaned:
        return True
    # Split on separators so "插件·技能·伙伴" is checked part by part.
    parts = [p.strip(":.：") for p in re.split(r"[·|丨/、,，\s]+", cleaned)]
    parts = [p for p in parts if p]
    if parts and all(p in UI_NOISE for p in parts):
        return True
    # Menu items carry a mnemonic suffix such as "(A)" or "(&A)": a single
    # letter right after the label. Require the letter not to continue into a
    # word, which is what distinguishes "另存为(A)" from "f(x) = ...".
    mnemonic = re.compile(r"[^(（\w]*[（(]\s*&?[A-Za-z]\s*[)）]\s*$")
    # Code and maths use parentheses and operators; never treat those as menus.
    looks_like_code = bool(re.search(r"[=+\-*/^<>{}\[\]]", cleaned))
    if (not looks_like_code and len(parts) >= 2
            and sum(bool(mnemonic.search(p)) for p in parts) >= max(2, len(parts) * 0.6)):
        return True
    # Otherwise require every fragment to be known chrome vocabulary.
    bare = [re.sub(r"\([^)]*\)", "", p) for p in parts]
    bare = [re.sub(r"[^\w\u4e00-\u9fff]+", "", p) for p in bare]
    bare = [p for p in bare if p]
    if len(bare) >= 3 and all(p in UI_NOISE for p in bare):
        return True
    # Purely numeric / punctuation-only lines are rarely the payload.
    if all(ch.isdigit() or ch in ":/.-%（）()" for ch in cleaned):
        return True
    return False


def available() -> bool:
    global _available
    if _available is None:
        try:
            import rapidocr_onnxruntime  # noqa: F401
            _available = True
        except Exception:
            _available = False
    return _available


def _get_engine():
    global _engine

    if _engine is not None:
        return _engine
    with _engine_lock:
        if _engine is None:
            from rapidocr_onnxruntime import RapidOCR

            _engine = RapidOCR()
    return _engine


_engine_lock = threading.Lock()
_warm_lock = threading.Lock()
_warmed = False


def warmup() -> None:
    """Load the OCR model in the background so the first question is fast.

   Safe to call repeatedly; returns immediately if warming already happened.
    """
    global _warmed
    if _warmed or not available():
        return
    with _warm_lock:
        if _warmed:
            return

        def load():
            global _warmed
            try:
                _get_engine()
            except Exception:
                return
            finally:
                _warmed = True

        threading.Thread(target=load, daemon=True, name="ocr-warmup").start()


def is_warm() -> bool:
    return _warmed


def _reconstruct(raw) -> list[OcrLine]:
    """Merge detector fragments into visual lines."""
    frags = []
    for item in raw or []:
        try:
            box, text, conf = item[0], item[1], float(item[2])
        except (IndexError, TypeError, ValueError):
            continue
        text = (text or "").strip()
        if len(text) < MIN_LINE_CHARS or conf < MIN_CONFIDENCE:
            continue
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        frags.append({
            "text": text, "conf": conf,
            "left": min(xs), "right": max(xs),
            "top": min(ys), "bottom": max(ys),
        })
    if not frags:
        return []

    frags.sort(key=lambda f: ((f["top"] + f["bottom"]) / 2, f["left"]))
    lines: list[list[dict]] = []
    for frag in frags:
        cy = (frag["top"] + frag["bottom"]) / 2
        h = max(1.0, frag["bottom"] - frag["top"])
        placed = False
        for group in lines:
            ref = group[0]
            ref_cy = (ref["top"] + ref["bottom"]) / 2
            ref_h = max(1.0, ref["bottom"] - ref["top"])
            if abs(cy - ref_cy) <= 0.6 * min(h, ref_h):
                group.append(frag)
                placed = True
                break
        if not placed:
            lines.append([frag])

    out: list[OcrLine] = []
    for group in lines:
        group.sort(key=lambda f: f["left"])
        text = _join_fragments(group)
        if not text:
            continue
        text = _fix_subscripts(text)
        out.append(OcrLine(
            text=text,
            confidence=sum(f["conf"] for f in group) / len(group),
            top=int(min(f["top"] for f in group)),
            left=int(min(f["left"] for f in group)),
            height=int(max(f["bottom"] for f in group) - min(f["top"] for f in group)),
        ))

    out.sort(key=lambda ln: (ln.top, ln.left))
    return out


def _join_fragments(group: list[dict]) -> str:
    """Join same-line fragments, inserting a separator only for real gaps."""
    if len(group) == 1:
        return group[0]["text"]
    group.sort(key=lambda f: f["left"])
    parts = [group[0]["text"]]
    for prev, cur in zip(group, group[1:]):
        gap = cur["left"] - prev["right"]
        height = max(1.0, prev["bottom"] - prev["top"])
        parts.append("  " if gap > 0.4 * height else "")
        parts.append(cur["text"])
    return "".join(parts).strip()


def recognize(img) -> OcrResult:
    """Recognise text in a PIL image. Always returns an OcrResult."""
    if not available():
        return OcrResult([], "")
    try:
        import numpy as np

        arr = np.array(img.convert("RGB"))
        result, _ = _get_engine()(arr)
        lines = _reconstruct(result)
        return OcrResult(lines, "\n".join(ln.text for ln in lines), img.width, img.height)
    except Exception:
        return OcrResult([], "")


def recognize_text(img) -> str | None:
    """Backwards-compatible plain-text helper."""
    res = recognize(img)
    return res.text or None
