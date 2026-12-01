"""Optional local OCR fallback (RapidOCR), used when the model cannot read images."""
from __future__ import annotations

_engine = None
_available: bool | None = None


def available() -> bool:
    global _available
    if _available is None:
        try:
            import rapidocr_onnxruntime  # noqa: F401
            _available = True
        except Exception:
            _available = False
    return _available


def recognize(img) -> str | None:
    global _engine
    if not available():
        return None
    try:
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR

        if _engine is None:
            _engine = RapidOCR()
        arr = np.array(img.convert("RGB"))
        result, _ = _engine(arr)
        if not result:
            return ""
        return "\n".join(line[1] for line in result)
    except Exception:
        return None
