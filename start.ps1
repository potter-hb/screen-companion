$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    python -m venv .venv
    & '.venv\Scripts\python.exe' -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
}
& '.venv\Scripts\python.exe' -m screen_ask @args
