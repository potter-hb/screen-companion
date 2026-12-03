# -*- mode: python ; coding: utf-8 -*-
"""Standalone issuer exe. The private key is NOT bundled: keep
license_private.pem next to the produced exe."""
import os

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.dirname(SPECPATH)

datas = []
binaries = []
hiddenimports = ["tools.make_license", "screen_ask.machine", "cryptography"]
for pkg in ("PySide6", "shiboken6"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    [os.path.join(ROOT, "tools", "license_gui.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["rapidocr_onnxruntime", "onnxruntime", "mss", "httpx"],
    noarchive=False,
    optimize=2,
)

_BAD_PREFIX = ("api-ms-win-",)
_BAD_NAMES = {"ucrtbase.dll", "icuuc.dll", "icudt78.dll", "oci.dll"}
a.binaries = [
    b for b in a.binaries
    if not os.path.basename(b[0]).lower().startswith(_BAD_PREFIX)
    and os.path.basename(b[0]).lower() not in _BAD_NAMES
]

pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="ScreenCompanionIssuer",
    debug=False, strip=False, upx=False, console=False,
    icon=os.path.join(ROOT, "screen-companion.ico"),
)
