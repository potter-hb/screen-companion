"""Question classification and per-type answer scaffolds.

A single generic prompt makes every answer the same shape: a long, evenly
weighted explanation. Users ask fundamentally different things of a screen,
so the answer needs a different skeleton for each.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class AnswerStyle:
    key: str
    label: str
    instruction: str


STYLES: dict[str, AnswerStyle] = {
    "issue": AnswerStyle(
        "issue", "问题定位",
        "这是在问屏幕上有什么问题。按这个顺序回答：\n"
        "1. **最主要的问题**：一句话点明，不要罗列多个并列项。\n"
        "2. **依据**：引用屏幕上支持这个判断的具体文字或数字。\n"
        "3. **影响**：不处理会怎样。\n"
        "4. **下一步**：最直接的一个动作。\n"
        "如果屏幕上并没有明显问题，直接说没有发现异常，不要硬凑。",
    ),
    "error": AnswerStyle(
        "error", "报错分析",
        "屏幕上有报错或异常。按这个顺序回答：\n"
        "1. **结论**：一句话说明这是什么错、影响什么。\n"
        "2. **根因**：从报错文本里定位到的直接原因，引用关键报错行。\n"
        "3. **修复**：给出可执行的具体步骤或代码改动，按优先级排序。\n"
        "4. **验证**：改完后怎么确认修好了。\n"
        "不要复述界面其他无关内容。",
    ),
    "code": AnswerStyle(
        "code", "代码讲解",
        "屏幕上是代码。按这个顺序回答：\n"
        "1. **这段在做什么**：一句话概括整体意图。\n"
        "2. **逐段拆解**：按代码块说明职责，指出关键变量和分支。\n"
        "3. **值得注意**：边界条件、潜在 bug、性能点。\n"
        "4. **可改进处**：具体、可落地的建议，不要泛泛而谈。\n"
        "引用代码时保持原始符号，不要改写成伪代码。",
    ),
    "translate": AnswerStyle(
        "translate", "翻译",
        "这是翻译请求。输出两列对照：左边原文，右边译文。"
        "保留原有排版和换行，专有名词、代码、路径、命令一律不译。"
        "如有一词多义，在行末用括号给出备选。",
    ),
    "summary": AnswerStyle(
        "summary", "内容总结",
        "这是总结请求。先给一句话核心结论，再给 3-5 条要点，"
        "每条不超过两行。如果内容有明确的待办或决定项，单独列出来。"
        "不要逐段复述原文。",
    ),
    "explain": AnswerStyle(
        "explain", "内容解释",
        "这是内容解释请求。先说明这是什么（界面 / 文档 / 数据 / 对话），"
        "再解释它在做什么或表达什么，最后指出用户下一步通常该关注什么。"
        "结构清晰但不要过长，控制在合理篇幅内。",
    ),
    "detail": AnswerStyle(
        "detail", "展开说明",
        "这是要求展开说明的请求，前面已经给过一次简短回答。"
        "不要重复上一轮的结论，直接补足细节：\n"
        "1. **关键细节**：上一轮没展开的参数、步骤、前提条件。\n"
        "2. **推理过程**：结论是怎么得出的，中间每一步的依据。\n"
        "3. **容易忽略的点**：边界情况、常见误区、副作用。\n"
        "4. **可操作的补充**：如果要做，具体怎么做。\n"
        "篇幅可以比上一轮长，但每一句都要有信息量。",
    ),
}

DEFAULT_STYLE = STYLES["explain"]

_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("issue", re.compile(
        r"主要.*问题|什么问题|有问题|问题在哪|哪里不对|看出.*问题|"
        r"有什么异常|关键.*问题", re.I)),
    ("error", re.compile(
        r"报错|错误|异常|失败|崩了|崩掉|exception|traceback|error|"
        r"为什么.*(不|没)|怎么回事|打不开|蓝屏|429|500|502|404", re.I)),
    ("code", re.compile(
        r"代码|函数|这段.*写|看一下.*程序|debug|重构|优化.*代码|"
        r"什么意思.*代码|实现.*功能|bug", re.I)),
    ("translate", re.compile(
        r"翻译|译成|英文|中文|日语|韩语|成中|成英|translate", re.I)),
    ("summary", re.compile(
        r"总结|概括|要点|提炼|核心是什么|一句话说|summary|tl;?dr", re.I)),
    ("explain", re.compile(
        r"解释|说明|是什么|讲一下|介绍|这.*什么意思|怎么看|如何理解", re.I)),
]


_DETAIL_PATTERN = re.compile(
    r"展开|更详细|详细.*说|再详细|详细一点|详细些|补充.*细节|再具体|深入", re.I
)


def classify(question: str) -> AnswerStyle:
    """Pick the answer skeleton from the user's wording."""
    text = (question or "").strip()
    if not text:
        return DEFAULT_STYLE
    if _DETAIL_PATTERN.search(text):
        return STYLES["detail"]
    for key, pattern in _PATTERNS:
        if pattern.search(text):
            return STYLES[key]
    return DEFAULT_STYLE


def build_instruction(question: str, base_system: str, ocr_text: str | None) -> tuple[str, AnswerStyle]:
    """Combine the user's system prompt with the style-specific scaffold."""
    style = classify(question)
    parts = [base_system.strip(), "", f"【回答结构 · {style.label}】", style.instruction]
    if ocr_text:
        parts += [
            "",
            "【屏幕文字】",
            "下面是从屏幕识别出的文字，已经按行整理。"
            "其中可能包含无关的界面按钮或菜单文字，请只关注与问题相关的部分：",
            ocr_text.strip(),
        ]
    return "\n".join(parts), style
