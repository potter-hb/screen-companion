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
    "choice": AnswerStyle(
        "choice", "选择题",
        "屏幕上是一道选择题。直接给答案，不要铺垫：\n"
        "1. **答案**：先写出正确选项的字母和内容，一行。\n"
        "2. **参考**：两三句说明为什么选它，点出关键判断依据。\n"
        "3. 其他选项为什么不选，一句话带过即可，不用逐个展开。\n"
        "不要描述网页、浏览器标签、答题卡、倒计时这些界面元素，只谈题目本身。",
    ),
    "blank": AnswerStyle(
        "blank", "填空题",
        "屏幕上是一道填空题。直接给答案，不要铺垫：\n"
        "1. **答案**：先写出应该填入的内容。\n"
        "2. **参考**：两三句说明是怎么算出来或推出来的。\n"
        "如果有多个空，按顺序标清楚。不要描述界面元素。",
    ),
    "essay": AnswerStyle(
        "essay", "分析论述题",
        "屏幕上是一道分析题或论述题，用户后面很可能继续追问。\n"
        "按这个顺序回答：\n"
        "1. **核心观点**：先给一句话结论。\n"
        "2. **分点展开**：3-5 个要点，每个要点有论据或例子。\n"
        "3. **边界与例外**：什么情况下结论不成立。\n"
        "4. **可以继续追问的方向**：列出用户可能想深入的角度。\n"
        "结构要清楚，方便后面逐点展开。",
    ),
    "coding": AnswerStyle(
        "coding", "代码题",
        "屏幕上是一道编程题，用户可能会贴报错回来继续修。\n"
        "按这个顺序回答：\n"
        "1. **思路**：两三句话说明解法和关键数据结构。\n"
        "2. **代码**：给完整可运行的实现，注明语言。\n"
        "3. **复杂度**：时间和空间。\n"
        "4. **易错点**：边界条件、常见坑。\n"
        "如果截图里已经有报错信息，优先分析报错并给修正后的代码。",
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

_EXAM_PATTERN = re.compile(
    r"答题|做题|这道题|题目|考试|笔试|单选|多选|填空|判断题", re.I
)
# A generic "what is on screen" question must not be claimed by the generic
# explanation rule; the screenshot markers should decide instead.
_GENERIC_ASK = re.compile(
    r"^(屏幕上|画面上|这张图|这个图|截图).*(是什么|有什么|什么题|什么内容)|"
    r"是什么题|请直接作答|请作答|直接作答", re.I
)
_CHOICE_PATTERN = re.compile(r"单选|多选|选择题|选项", re.I)
_BLANK_PATTERN = re.compile(r"填空", re.I)
_ESSAY_PATTERN = re.compile(r"论述|分析题|简答|谈谈|如何看待", re.I)
_CODING_PATTERN = re.compile(r"编程题|算法题|代码题|实现.*函数|写.*代码", re.I)


def classify(question: str, screen_text: str = "") -> AnswerStyle:
    """Pick the answer skeleton from the question and what is on screen.

    The user's wording wins when it names a type. Otherwise the recognised
    text decides, since an exam page carries its own markers (单选题, 填空题).
    """
    text = (question or "").strip()
    generic = bool(_GENERIC_ASK.search(text))
    if _DETAIL_PATTERN.search(text):
        return STYLES["detail"]
    if _BLANK_PATTERN.search(text):
        return STYLES["blank"]
    if _ESSAY_PATTERN.search(text):
        return STYLES["essay"]
    if _CODING_PATTERN.search(text):
        return STYLES["coding"]

    # Explicit intent in the question beats markers on screen.
    if not generic:
        for key, pattern in _PATTERNS:
            if pattern.search(text):
                return STYLES[key]

    # Fall back to markers in the screenshot itself.
    screen = (screen_text or "")[:4000]
    if _CHOICE_PATTERN.search(text) or _CHOICE_PATTERN.search(screen):
        return STYLES["choice"]
    if "A." in screen or "A、" in screen:
        return STYLES["choice"]

    if _BLANK_PATTERN.search(screen) or "____" in screen:
        return STYLES["blank"]
    if _ESSAY_PATTERN.search(screen):
        return STYLES["essay"]
    if _CODING_PATTERN.search(screen) or "def " in screen or "示例输入" in screen:
        return STYLES["coding"]
    if _EXAM_PATTERN.search(screen):
        return STYLES["choice"]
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
