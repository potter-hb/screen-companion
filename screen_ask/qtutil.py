"""Small PIL -> Qt conversion helpers."""
from __future__ import annotations

import io

from PySide6.QtGui import QPixmap


def pil_to_pixmap(img) -> QPixmap:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    pm = QPixmap()
    pm.loadFromData(buf.getvalue())
    return pm
