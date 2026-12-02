"""Build a single-file exe. The private signing key is never included.

  python tools/build_release.py

Output: dist/ScreenCompanion.exe
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        str(ROOT / "tools" / "release.spec"),
    ]
    print("running:", " ".join(cmd[:6]), "...")
    return subprocess.call(cmd, cwd=str(ROOT))


if __name__ == "__main__":
    sys.exit(main())
