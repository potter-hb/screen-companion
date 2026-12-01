@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo [ScreenAsk] Creating virtual environment...
  python -m venv .venv
  ".venv\Scripts\python.exe" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
)
".venv\Scripts\python.exe" -m screen_ask %*
