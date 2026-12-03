"""Build the owner-only issuer exe (no private key inside)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    return subprocess.call(
        [sys.executable, "-m", "PyInstaller", "--noconfirm",
         "--distpath", str(ROOT / "dist"),
         "--workpath", str(ROOT / "build-issuer"),
         str(ROOT / "tools" / "issuer.spec")],
        cwd=str(ROOT),
    )


if __name__ == "__main__":
    sys.exit(main())
