"""Offline activation codes signed with Ed25519.

The private key never ships: only the public key below is embedded, so a
packaged copy can verify codes but cannot mint them. Codes carry an expiry
date and a licensee name, both covered by the signature.
"""
from __future__ import annotations

import base64
import datetime
import json
from pathlib import Path

# Public half of the owner's signing key (see tools/make_license.py --init).
PUBLIC_KEY_B64 = "n0x1DDzRm1AQIt_tEZFOHhQAQmsR2vKzEa7Z-pnCwrM"

CODE_VERSION = 1


def data_dir() -> Path:
    """Writable folder next to the exe when packaged, project root otherwise."""
    import sys

    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def license_path() -> Path:
    return data_dir() / "license.dat"


def _b64d(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def verify_code(code: str) -> tuple[bool, dict | str]:
    """Return (ok, info) or (ok, reason). Never raises on bad input."""
    try:
        payload_b64, sig_b64 = code.strip().split(".")
        payload = json.loads(_b64d(payload_b64))
        sig = _b64d(sig_b64)
    except Exception:
        return False, "激活码格式不对"
    if not PUBLIC_KEY_B64:
        return False, "程序未内置公钥"
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        pub = Ed25519PublicKey.from_public_bytes(_b64d(PUBLIC_KEY_B64))
        pub.verify(sig, payload_b64.encode("ascii"))
    except Exception:
        return False, "签名校验失败，激活码无效"
    if payload.get("v") != CODE_VERSION:
        return False, "激活码版本不支持"
    try:
        exp = datetime.date.fromisoformat(payload["exp"])
    except Exception:
        return False, "激活码缺少有效期"
    if exp < datetime.date.today():
        return False, f"激活码已于 {exp.isoformat()} 过期"
    info = {"name": payload.get("name", ""), "exp": exp.isoformat()}
    bound = payload.get("mid")
    if bound:
        from . import machine

        if machine.normalize(bound) != machine.normalize(machine.fingerprint()):
            return False, "激活码绑定了其它机器，与本机指纹不符"
        info["mid"] = machine.fingerprint()
    return True, info


def saved_code() -> str:
    try:
        return license_path().read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def save_code(code: str) -> None:
    license_path().write_text(code.strip(), encoding="utf-8")


def status() -> tuple[bool, dict | str]:
    # Cache by file mtime/size so per-question and periodic checks are cheap.
    path = license_path()
    try:
        st = path.stat()
        key = (st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    if key is not None and _STATUS_CACHE.get("key") == key:
        return _STATUS_CACHE["val"]
    code = saved_code()
    val = (False, "未激活") if not code else verify_code(code)
    if key is not None:
        _STATUS_CACHE["key"] = key
        _STATUS_CACHE["val"] = val
    return val


_STATUS_CACHE: dict = {}
