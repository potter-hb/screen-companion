# ScreenCompanion · AI 陪伴助手

自动识屏、快捷回答、有效互动的桌面 AI 陪伴助手。框选或截取屏幕上的任意内容，
本地识别文字，交给 AI 作答，结果显示在一个半透明、置顶的悬浮面板里。
全局快捷键随时唤醒、随时关闭，不抢焦点、不打扰你正在使用的应用。

## 功能

- 自动识屏：区域框选、当前窗口、自动识别三种方式，指哪答哪。
- 快捷回答：RapidOCR 在本地识别中英文字，再发送给你配置的模型作答。
- 有效互动：Markdown 渲染、就地追问、一键复制、历史记录回看。
- 快捷唤醒 / 关闭：全局快捷键后台常驻，任意界面都能触发；托盘图标双击即可显示/隐藏。
- 不打扰其他应用：面板显示时不抢占焦点；其他应用切到前台时，面板仍保持置顶可见。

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
| 区域截图提问 | Ctrl+Alt+A |
| 当前窗口提问 | Ctrl+Alt+W |
| 显示 / 隐藏面板 | Ctrl+Alt+Q |
| 开关自动模式 | Ctrl+Alt+Z |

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
- `hotkeys`：四个全局快捷键。
- `system_prompt`：助手提示词。

### 关于模型与视觉

默认使用本地 OCR + 文本模型，这条链路已验证可靠。
如改用可靠支持图片输入的端点，可在设置中开启视觉模式。

## 自检

```powershell
.\.venv\Scripts\python.exe -m screen_ask --selftest   # 截屏 + 识别 + 调用模型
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
  ocr.py           本地 RapidOCR
  hotkeys.py       Win32 全局快捷键
  config.py        配置加载/保存/预填
  qtutil.py        PIL→Qt 转换
  ui/              悬浮面板、区域框选、设置对话框
tools/probe_vision.py  模型读图能力探测
```

## 许可证

MIT，见 `LICENSE`。
