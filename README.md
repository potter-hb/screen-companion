# ScreenCompanion · AI 陪伴助手

自动识屏、快捷回答、有效互动的桌面 AI 陪伴助手。框选或截取屏幕上的任意内容，
本地识别文字，交给 AI 作答，结果显示在一个半透明、置顶的悬浮面板里。
全局快捷键随时唤醒、随时关闭，不抢焦点、不打扰你正在使用的应用。

## 功能

- 自动识屏：一键全屏识别，不用拖框；另有自动模式定时识别。
- 快捷回答：RapidOCR 在本地识别中英文字，再发送给你配置的模型作答。
- 有效互动：Markdown 渲染、就地追问、一键复制、历史记录回看。
- 快捷唤醒 / 关闭：全局快捷键后台常驻，任意界面都能触发；托盘图标双击即可显示/隐藏。
- 不打扰其他应用：面板显示时不抢占焦点；其他应用切到前台时，面板仍保持置顶可见。
- 防捕获：面板默认调用 Windows 原生 `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)`，
  OBS、系统截图与多数会议共享都抓不到这个悬浮面板（可在设置中关闭）。
- 分类型回答：按提问类型切换回答骨架（问题定位 / 报错分析 / 代码讲解 / 翻译 / 总结 / 内容解释）。
- 思考过程可见：状态栏实时显示"正在识别文字 / 识别到 N 行 / 正在思考（Xs）"，
  回答区只保留最终结果，过程不混进答案。
- 会话管理：`⊕` 开新会话，`≣` 打开会话记录，按今天 / 昨天 / 日期分组，
  可重命名按任务分类，双击载入整段历史继续翻看。
- 无外壳模式：透明度滑块拖到 0，背景和边框完全消失，只留文字和控件，
  文字带投影保证可读。
- 内容过滤：OCR 先按版面重建成行，再剔除菜单栏、按钮、时间戳等界面噪声。
- 鼠标侧键：全局快捷键支持 `mouse4` / `mouse5` / `middle`，走低级鼠标钩子。
- 冲突检测：设置里实时提示重复绑定，冲突时阻止保存。
- 显示调节：字号、字体族、背景不透明度可调，面板上有一键「清晰」按钮。
- 鼠标穿透：可选让点击落到下层窗口，面板只用于阅读。

## 快速开始

Windows 10/11，已安装 Python 3.10+。

双击 `run.bat`，或在 PowerShell 中执行：

```powershell
.\start.ps1
```

首次运行会自动创建虚拟环境并从清华镜像安装依赖。也可以手动安装：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
.\.venv\Scripts\python.exe -m screen_ask
```

启动后程序常驻系统托盘，悬浮面板出现在屏幕右上角。

## 默认快捷键

| 操作 | 快捷键 |
| --- | --- |
| 全屏识别 | Ctrl+Alt+A |
| 显示 / 隐藏面板 | Ctrl+Alt+Q |
| 开关自动模式 | Ctrl+Alt+Z |

面板顶部常驻一行快捷键提示，改绑定后自动更新。

均可在「设置」中修改。托盘图标右键菜单提供同样功能。

## 工作原理

1. 截屏：`mss` 抓取全屏 / 区域 / 前台窗口（Win32 + DWM 获取窗口边界）。
2. 识别：RapidOCR 在本地把截图转成文字（默认路径，可靠且离线）。
3. 作答：把文字通过 OpenAI 兼容的 Responses 接口发送给你配置的模型。
4. 展示：回答渲染到半透明置顶面板，可继续追问。

## 配置

配置保存在程序目录下的 `config.json`（首次运行自动生成，模板见 `config.example.json`）。
首次运行会尝试从本机 `~/.codex/config.toml` 读取网关地址与令牌，做到开箱即用。

主要字段：

- `base_url` / `api_key` / `model`：API 端点、密钥与模型。
- `use_vision`：是否直接把截图发给视觉模型。默认 `false`（走本地 OCR）。
- `ocr_fallback`：视觉失败时是否回退到本地 OCR。
- `auto_interval_sec`：自动模式截取间隔。
- `panel_opacity`：面板背景不透明度（0.4–1.0）。
- `protect_from_capture`：是否禁止录屏 / 截图捕获面板（默认 `true`）。依赖 Windows 10 2004+，
  更老的系统会静默降级，面板照常显示。
- `font_family` / `font_size`：回答区字体与字号（默认微软雅黑 UI / 13pt）。
- `click_through`：鼠标穿透，开启后点击落到下层窗口（默认 `false`）。
- `hotkeys`：四个全局快捷键。
- `system_prompt`：助手提示词。

### 快捷键写法

修饰键用 `ctrl` / `alt` / `shift` / `win`，主键可以是字母、数字、`F1`–`F12`、
`space` / `enter` / `tab` / `esc` 等，也可以是鼠标键 `mouse4`、`mouse5`、`middle`。
组合写成 `ctrl+alt+a`、`ctrl+mouse4`。

设置里点击快捷键按钮即可录制：按下想要的组合会自动填入，按 `Esc` 取消。
鼠标侧键需要在录制状态下直接按侧键。

两个快捷键绑定到同一组合时，设置面板会标红提示并阻止保存。

### 关于模型与视觉

默认使用本地 OCR + 文本模型，这条链路已验证可靠。
如改用可靠支持图片输入的端点，可在设置中开启视觉模式。

## 自检

```powershell
.\.venv\Scripts\python.exe -m screen_ask --selftest   # 截屏 + 识别 + 调用模型
.\.venv\Scripts\python.exe tools\make_quiz_screens.py # 生成带标准答案的题目页
.\.venv\Scripts\python.exe tools\make_leetcode_shots.py # 拉取真实算法题并渲染成 CSDN 风格页
.\.venv\Scripts\python.exe tools\grade_quiz.py        # 题目页 + 真实网页判分
.\.venv\Scripts\python.exe tools\grade_leetcode.py    # 算法题判分（思路 + 复杂度）
.\.venv\Scripts\python.exe tools\probe_affinity.py     # 验证窗口防捕获 API
.\.venv\Scripts\python.exe tools\test_panel_interaction.py  # 拖拽/点击/缩放不阻塞
.\.venv\Scripts\python.exe tools\probe_vision.py      # 探测各模型读图能力
```

## 隐私与使用边界

- 截图与识别出的文字只会发送给你自己在配置中填写的端点；OCR 在本地完成，程序不含任何遥测。
- 密钥仅保存在本机 `config.json`，请勿将该文件提交到公共仓库（已在 `.gitignore` 中忽略）。
- 本工具面向日常学习、阅读与办公陪伴场景，请遵守所在平台与用人单位的规则。

## 项目结构

```
screen_ask/
  __main__.py      入口（含 --selftest / --smoke）
  app.py           主控：截屏→提问→后台调用→面板、托盘、自动模式
  ai.py            OpenAI Responses 客户端
  capture.py       截屏与窗口边界、图像哈希
  winproc.py       Win32 窗口保护（SetWindowDisplayAffinity、鼠标穿透）
  ocr.py           本地 RapidOCR
  prompts.py       提问分类与分类型回答骨架
  hotkeys.py       Win32 全局快捷键 + 鼠标侧键钩子
  config.py        配置加载/保存/预填
  qtutil.py        PIL→Qt 转换
  ui/              悬浮面板、区域框选、设置对话框
tools/probe_vision.py  模型读图能力探测
tools/probe_affinity.py  防捕获 API 验证
tools/make_quiz_screens.py  生成题目页与真实网页截图（含标准答案）
tools/make_leetcode_shots.py  拉取 LeetCode 真题并渲染为 CSDN 风格页
tools/grade_quiz.py  端到端判分
tools/grade_leetcode.py  算法题判分
```

判分覆盖 5 张题目页（数学 / 英语 / 编程 / 化学 / 英文阅读，共 15 个采分点）和
2 张真实浏览器渲染的网页。真实网页除了检查关键事实，还检查模型是否如实标注
OCR 乱码段落，而不是硬编。

算法题部分从 LeetCode 中国站拉取 5 道真题（两数之和、有效的括号、合并两个有序链表、
爬楼梯、最长公共前缀），渲染成 CSDN 题解页的版式，检查回答是否点明最优解法
（哈希表 / 栈 / 双指针 / 动态规划）和时间复杂度。

## 许可证

MIT，见 `LICENSE`。

## 打包与授权

打包成单文件 exe（核心代码编译进包，不随包散落脚本）：

```powershell
.\.venv\Scripts\python.exe tools\build_release.py
# 产物：dist\ScreenCompanion.exe
```

授权采用 Ed25519 离线签名激活码：

- 私钥在 `tools/license_private.pem`（已 gitignore，**不会进包**），只在你手里。
- 程序内只嵌公钥，能校验但不能伪造激活码。
- 发码：`python tools/make_license.py --name 朋友A --days 30`，把输出的一串给朋友。
- 一机一码：朋友在激活框里复制「本机指纹」发给你，然后
  `python tools/make_license.py --name 朋友A --days 30 --machine <指纹>`。
  绑定码只在该指纹的机器上生效；不带 `--machine` 的码仍是不绑定通用码。
  查本机指纹：`python tools/make_license.py --fingerprint`。
- 朋友首次启动会看到激活框，粘贴激活码即可；到期后需新码。
- 激活状态存在 exe 旁的 `license.dat`；设置面板里也能看到有效期和换码入口。

首次生成密钥对：`python tools/make_license.py --init`，
把打印的公钥填进 `screen_ask/license.py` 的 `PUBLIC_KEY_B64`。

开发调试加 `--dev` 跳过激活闸门；`--version` 查看版本与授权状态
（无控制台 exe 会同时写 `version_info.txt`）。
