"""PyInstaller entry point."""
import sys
import traceback
from pathlib import Path


def _run() -> int:
    from screen_ask.__main__ import main

    return main()

if __name__ == "__main__":
    try:
        raise SystemExit(_run())
    except SystemExit:
        raise
    except BaseException:
        # a --noconsole exe has nowhere to print; keep the traceback on disk
        try:
            target = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path.cwd()
            (target / "crash.txt").write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        raise SystemExit(1)
