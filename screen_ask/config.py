"""Configuration loading/saving, with optional prefill from a local Codex config."""
from __future__ import annotations

import json
import os
import sys
import tomllib
from pathlib import Path

# Packaged (PyInstaller) runs unpack to a temp dir; keep user data next to
# the exe so config, history and captures survive between launches.
if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(sys.executable).resolve().parent
else:
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.json"

DEFAULT_SYSTEM_PROMPT = (
    "你是一个桌面 AI 陪伴助手。用户会提供从屏幕识别出的文字或截图。"
    "请理解画面内容，给出清晰、准确、有帮助的中文回应，语气友好自然。"
    "涉及外文可翻译，涉及代码可解释思路，涉及报错可帮忙分析原因。"
    "不要编造画面中不存在的内容；识别不清之处要明确说明。"
)

DEFAULTS = {
    "base_url": "http://127.0.0.1:57321/gw/codex/v1",
    "api_key": "",
    "model": "qwen4-max",
    "use_vision": False,
    "ocr_fallback": True,
    "system_prompt": DEFAULT_SYSTEM_PROMPT,
    "auto_interval_sec": 6,
    "auto_on": False,
    "auto_target": "active_window",
    "panel_opacity": 0.9,
    "protect_from_capture": True,
    "font_family": "",
    "font_size": 12,
    "click_through": False,
    "max_image_side": 1600,
    "request_timeout_sec": 120,
    "hotkeys": {
        "snip": "ctrl+alt+a",
        "toggle_panel": "ctrl+alt+q",
        "focus_input": "ctrl+alt+f",
        "toggle_auto": "ctrl+alt+z",
    },
}


def _codex_prefill() -> dict:
    """Best-effort read of the local Codex gateway so the tool works out of the box."""
    cfg = Path(os.path.expanduser("~")) / ".codex" / "config.toml"
    out: dict = {}
    try:
        with cfg.open("rb") as fh:
            data = tomllib.load(fh)
        if data.get("model"):
            out["model"] = data["model"]
        providers = data.get("model_providers", {})
        custom = providers.get("custom") or next(iter(providers.values()), {})
        if custom.get("base_url"):
            out["base_url"] = custom["base_url"]
        token = custom.get("experimental_bearer_token") or custom.get("api_key")
        if token:
            out["api_key"] = token
    except Exception:
        pass
    return out


def _merge(base: dict, extra: dict) -> None:
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v


class Config:
    def __init__(self, data: dict):
        self.data = data

    @classmethod
    def load(cls) -> "Config":
        data = json.loads(json.dumps(DEFAULTS))
        if CONFIG_PATH.exists():
            try:
                stored = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                _merge(data, stored)
            except Exception:
                pass
        else:
            _merge(data, _codex_prefill())
        # Drop bindings for actions that no longer exist.
        data["hotkeys"] = {k: v for k, v in data.get("hotkeys", {}).items() if k in DEFAULTS["hotkeys"]}
        return cls(data)

    def save(self) -> None:
        CONFIG_PATH.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def get(self, key, default=None):
        return self.data.get(key, default)
