"""Stable per-machine fingerprint for binding activation codes.

Combines the Windows install GUID with the SMBIOS UUID so the id survives
reboots and app reinstalls, but differs between machines.
"""
from __future__ import annotations

import hashlib
import re
import subprocess

_CACHE: str | None = None


def _machine_guid() -> str:
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Cryptography",
            0,
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        ) as k:
            return str(winreg.QueryValueEx(k, "MachineGuid")[0])
    except OSError:
        return ""


def _smbios_uuid() -> str:
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_ComputerSystemProduct).UUID"],
            capture_output=True, text=True, timeout=15,
        )
        return out.stdout.strip()
    except Exception:
        return ""


def fingerprint() -> str:
    """XXXX-XXXX-XXXX-XXXX, stable for this Windows install + board."""
    global _CACHE
    if _CACHE:
        return _CACHE
    raw = (_machine_guid() + "|" + _smbios_uuid()).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()[:16].upper()
    _CACHE = "-".join(digest[i:i + 4] for i in range(0, 16, 4))
    return _CACHE


def normalize(text: str) -> str:
    return re.sub(r"[^0-9a-fA-F]", "", text or "").lower()
