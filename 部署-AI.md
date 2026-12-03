# 部署 Runbook（供 AI / 自动化执行）

目标：在本机把 ScreenCompanion 跑起来或打包。所有命令幂等；按顺序执行，
每步有验证 gate，失败即停并报告。路径以仓库根 `ROOT` 为基准。

## 0. 前置探测

```powershell
python --version          # 源码版需 >=3.10；exe 版不需要
Test-Path .venv\Scripts\python.exe
```

- 若只交付 exe：跳过 1–3，直接 4。
- 若源码运行/打包：继续。

## 1. 虚拟环境 + 依赖（幂等）

```powershell
if (-not (Test-Path .venv\Scripts\python.exe)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple cryptography pyinstaller
```

gate：`.\.venv\Scripts\python.exe -c "import PySide6, rapidocr_onnxruntime, cryptography; print('ok')"` 输出 ok。

## 2. 授权密钥（仅作者机；幂等）

```powershell
if (-not (Test-Path tools\license_private.pem)) { .\.venv\Scripts\python.exe tools\make_license.py --init }
```

gate：`tools\license_private.pem` 存在；`screen_ask\license.py` 的 `PUBLIC_KEY_B64` 非空。
若刚 --init，把打印的公钥写入 `PUBLIC_KEY_B64` 后继续。

## 3. 回归测试（gate）

```powershell
.\.venv\Scripts\python.exe tools\run_all_tests.py
```

gate：退出码 0。任一 FAIL 先修复再继续。

## 4. 运行 / 打包

源码运行（跳过激活闸门用 --dev）：
```powershell
.\.venv\Scripts\python.exe -m screen_ask --dev
```
打包：
```powershell
.\.venv\Scripts\python.exe tools\build_release.py    # dist\ScreenCompanion.exe
.\.venv\Scripts\python.exe tools\build_issuer.py     # dist\ScreenCompanionIssuer.exe
```
gate：`dist\ScreenCompanion.exe --version` 写出 `version_info.txt` 且无 `crash.txt`。

## 5. 激活（使用者机）

- 通用码：写入 exe 同目录 `license.dat`，或首启激活框粘贴。
- 一机一码：先 `tools\make_license.py --fingerprint` 取指纹，作者
  `--machine <指纹>` 发码，再写入 `license.dat`。
gate：`--version` 显示 `activated for <name> until <date>`。

## 6. 配置接口（必需，非 Codex++ 依赖）

编辑 exe 同目录 `config.json`（或设置面板）：
`base_url`（OpenAI 兼容 /responses）、`api_key`、`model`。
gate：`tools\test_core_pipeline.py` 的 “exam answered” PASS。

## 约束 / 禁止

- 不要把 `tools/license_private.pem`、`license.dat` 放进任何分发包。
- 不要修改 `tools/release.spec` / `issuer.spec` 的 DLL 过滤（ucrtbase/icuuc/oci/api-ms-win），
  否则 Qt 报 ERROR_PROC_NOT_FOUND。
- 分享只给 `ScreenCompanion.exe`；发码器仅作者持有。
