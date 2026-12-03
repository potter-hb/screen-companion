# -*- mode: python ; coding: utf-8 -*-
"""Release spec: single-file exe, with stale API-set forwarders removed.

Pillow's libheif ships api-ms-win-*.dll forwarders; bundling them shadows the
real Windows API sets and makes Qt6 fail with ERROR_PROC_NOT_FOUND.
"""
import os

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.dirname(SPECPATH)

datas = [(os.path.join(ROOT, "screen-companion.png"), ".")]
binaries = []
hiddenimports = []
for pkg in ("rapidocr_onnxruntime", "PySide6", "shiboken6"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    [os.path.join(ROOT, "launcher.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=2,
)

# Drop stale system DLLs that some wheels / the host Python bundle. An older
# ucrtbase.dll in the app dir shadows the newer Windows one and makes Qt6
# fail with ERROR_PROC_NOT_FOUND (127).
_BAD_PREFIX = ("api-ms-win-",)
# Oracle instant-client DLLs leak in from PATH; their ICU build conflicts
# with the one Qt6 expects (ERROR_PROC_NOT_FOUND).
_BAD_NAMES = {"ucrtbase.dll", "icuuc.dll", "icudt78.dll", "oci.dll"}
a.binaries = [
    b for b in a.binaries
    if not os.path.basename(b[0]).lower().startswith(_BAD_PREFIX)
    and os.path.basename(b[0]).lower() not in _BAD_NAMES
]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ScreenCompanion",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(ROOT, "screen-companion.ico"),
)
