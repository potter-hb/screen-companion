"""License / anti-leak regression: signing, binding, expiry, tamper, no source."""
from __future__ import annotations

import base64
import datetime
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from screen_ask import license, machine

PY = str(ROOT / ".venv" / "Scripts" / "python.exe")


def mint(*args) -> str:
    r = subprocess.run([PY, str(ROOT / "tools" / "make_license.py"), *args],
                       capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip().splitlines()[0]


def main() -> int:
    ok = True

    def chk(label, cond, extra=""):
        nonlocal ok
        ok = ok and bool(cond)
        print(f"  [{'PASS' if cond else 'FAIL'}] {label}" + (f"  {extra}" if extra else ""))

    fp = machine.fingerprint()
    bound = mint("--name", "t", "--days", "30", "--machine", fp)
    good, info = license.verify_code(bound)
    chk("bound code accepted", good and info.get("mid") == fp)

    other = mint("--name", "t", "--days", "30", "--machine", "AAAA-BBBB-CCCC-DDDD")
    bad, why = license.verify_code(other)
    chk("foreign-machine rejected", not bad, str(why))

    unbound = mint("--name", "t", "--days", "30")
    good2, info2 = license.verify_code(unbound)
    chk("unbound accepted", good2 and "mid" not in info2)

    pb, sb = bound.split(".")
    payload = json.loads(base64.urlsafe_b64decode(pb + "=="))
    payload["exp"] = (datetime.date.today() + datetime.timedelta(days=999)).isoformat()
    pb2 = base64.urlsafe_b64encode(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    ).decode().rstrip("=")
    bad2, _ = license.verify_code(f"{pb2}.{sb}")
    chk("tampered expiry rejected", not bad2)

    # expired but correctly signed
    from cryptography.hazmat.primitives import serialization
    priv = serialization.load_pem_private_key(
        (ROOT / "tools" / "license_private.pem").read_bytes(), password=None)
    exp = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    p = json.dumps({"v": 1, "name": "x", "exp": exp}, separators=(",", ":"))
    pbb = base64.urlsafe_b64encode(p.encode()).decode().rstrip("=")
    sig = base64.urlsafe_b64encode(priv.sign(pbb.encode())).decode().rstrip("=")
    bad3, why3 = license.verify_code(f"{pbb}.{sig}")
    chk("expired rejected", not bad3, str(why3))

    # save / load round trip
    saved = license.saved_code()
    license.save_code(bound)
    st, _ = license.status()
    chk("saved status ok", st)
    if saved:
        license.save_code(saved)
    else:
        license.license_path().unlink(missing_ok=True)

    # anti-leak: no private key material in shipped package sources
    src = (ROOT / "screen_ask" / "license.py").read_text(encoding="utf-8")
    chk("no private key in license module", "PRIVATE" not in src and "private_bytes" not in src)
    chk("public key embedded", bool(license.PUBLIC_KEY_B64))

    print("ALL PASS" if ok else "SOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
