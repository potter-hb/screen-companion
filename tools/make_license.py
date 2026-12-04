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


def default_key_path() -> Path:
    """Next to the exe when packaged, tools/ when running from source."""
    import sys

    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "license_private.pem"
    return KEY_PATH


def history_path() -> Path:
    """Issued-code log lives beside the private key (owner-only, never shipped)."""
    return default_key_path().parent / "issued_codes.jsonl"


def record(code: str, name: str, days: int, machine: str) -> None:
    import time as _t

    rec = {
        "ts": _t.time(),
        "time": _t.strftime("%Y-%m-%d %H:%M:%S"),
        "name": name,
        "days": days,
        "exp": (datetime.date.today() + datetime.timedelta(days=days)).isoformat(),
        "machine": machine.strip(),
        "code": code,
    }
    try:
        with history_path().open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def load_history() -> list[dict]:
    p = history_path()
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return list(reversed(out))


def mint(name: str, days: int, machine: str = "", key_path: Path | None = None) -> str:
    """Return a signed activation code. Raises if the private key is missing."""
    from cryptography.hazmat.primitives import serialization

    path = key_path or default_key_path()
    priv = serialization.load_pem_private_key(path.read_bytes(), password=None)
    exp = (datetime.date.today() + datetime.timedelta(days=days)).isoformat()
    fields = {"v": 1, "name": name, "exp": exp}
    if machine.strip():
        fields["mid"] = machine.strip()
    payload = json.dumps(fields, ensure_ascii=False, separators=(",", ":"))
    payload_b64 = _b64(payload.encode("utf-8"))
    sig = priv.sign(payload_b64.encode("ascii"))
    return f"{payload_b64}.{_b64(sig)}"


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
    if not default_key_path().exists():
        print("no private key; run --init first")
        return 1
    code = mint(name, days, MACHINE)
    record(code, name, days, MACHINE)
    print(code)
    exp = (datetime.date.today() + datetime.timedelta(days=days)).isoformat()
    bound = f" | machine {MACHINE}" if MACHINE else " | any machine"
    print(f"# {name} | expires {exp}{bound}", file=sys.stderr)
    return 0


MACHINE = ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--fingerprint", action="store_true",
                    help="print this machine's fingerprint and exit")
    ap.add_argument("--name", default="friend")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--machine", default="",
                    help="bind the code to a fingerprint (one machine per code)")
    ap.add_argument("--history", action="store_true",
                    help="list previously issued codes")
    args = ap.parse_args()
    if args.history:
        for r in load_history():
            bound = r["machine"] or "any"
            print(f"{r['time']}  {r['name']}  exp {r['exp']}  machine {bound}")
            print(f"    {r['code']}")
        return 0
    if args.fingerprint:
        sys.path.insert(0, str(ROOT))
        from screen_ask import machine
        print(machine.fingerprint())
        return 0
    global MACHINE
    MACHINE = args.machine.strip()
    return init() if args.init else issue(args.name, args.days)


if __name__ == "__main__":
    sys.exit(main())
