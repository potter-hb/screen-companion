"""Owner-only tool: mint time-limited activation codes.

The private key lives in tools/license_private.pem and is gitignored; it is
never packaged. Keep it safe: anyone holding it can mint codes.

  python tools/make_license.py --init                 # create the key pair once
  python tools/make_license.py --name 朋友A --days 30  # print a code
"""
from __future__ import annotations

import argparse
import base64
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY_PATH = Path(__file__).resolve().parent / "license_private.pem"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def init() -> int:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    if KEY_PATH.exists():
        print(f"key already exists: {KEY_PATH}")
        return 1
    priv = Ed25519PrivateKey.generate()
    KEY_PATH.write_bytes(
        priv.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    pub = priv.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    print("private key written to", KEY_PATH)
    print("embed this public key in screen_ask/license.py PUBLIC_KEY_B64:")
    print(_b64(pub))
    return 0


def issue(name: str, days: int) -> int:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    if not KEY_PATH.exists():
        print("no private key; run --init first")
        return 1
    priv = serialization.load_pem_private_key(KEY_PATH.read_bytes(), password=None)
    exp = (datetime.date.today() + datetime.timedelta(days=days)).isoformat()
    payload = json.dumps(
        {"v": 1, "name": name, "exp": exp}, ensure_ascii=False, separators=(",", ":")
    )
    payload_b64 = _b64(payload.encode("utf-8"))
    sig = priv.sign(payload_b64.encode("ascii"))
    print(f"{payload_b64}.{_b64(sig)}")
    print(f"# {name} | expires {exp}", file=sys.stderr)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--name", default="friend")
    ap.add_argument("--days", type=int, default=30)
    args = ap.parse_args()
    return init() if args.init else issue(args.name, args.days)


if __name__ == "__main__":
    sys.exit(main())
