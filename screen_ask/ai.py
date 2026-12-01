"""Minimal OpenAI-compatible Responses API client (works with the local Codex gateway)."""
from __future__ import annotations

import httpx

from . import capture
from .prompts import classify


class AIError(RuntimeError):
    pass


class AIClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 120):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def ask(
        self,
        question: str,
        system_prompt: str,
        image=None,
        ocr_text: str | None = None,
        use_vision: bool = True,
        max_image_side: int = 1600,
    ) -> str:
        text = question.strip()
        style = classify(question)
        instruction = _with_style(system_prompt, style)
        content: list[dict] = [{"type": "input_text", "text": text}]
        if image is not None and use_vision:
            content.append(
                {
                    "type": "input_image",
                    "image_url": capture.to_data_url(image, max_image_side),
                    "detail": "auto",
                }
            )
        return self._post(instruction, [{"role": "user", "content": content}])

    def ask_ocr(self, question: str, system_prompt: str, ocr_text: str) -> str:
        """Ask over already-recognised text, applying the style scaffold."""
        style = classify(question)
        instruction = _with_style(system_prompt, style)
        text = f"{question.strip()}\n\n[屏幕识别文字]\n{ocr_text.strip()}"
        return self._post(instruction, [
            {"role": "user", "content": [{"type": "input_text", "text": text}]}
        ])

    def _post(self, instruction: str, conversation: list[dict]) -> str:
        body = {
            "model": self.model,
            "instructions": instruction,
            "input": conversation,
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            resp = httpx.post(
                f"{self.base_url}/responses", json=body, headers=headers, timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            raise AIError(f"网络请求失败：{exc}") from exc
        if resp.status_code != 200:
            raise AIError(f"接口返回 {resp.status_code}：{_error_detail(resp)}")
        try:
            data = resp.json()
        except ValueError as exc:
            raise AIError("接口返回了无法解析的内容") from exc
        return _extract_text(data)


def _with_style(system_prompt: str, style) -> str:
    return "\n".join([
        system_prompt.strip(), "",
        f"【回答结构 · {style.label}】", style.instruction,
    ])


def _error_detail(resp: httpx.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                return err.get("message") or str(err)
            return data.get("message") or resp.text[:300]
    except ValueError:
        pass
    return resp.text[:300]


def _extract_text(data: dict) -> str:
    if data.get("status") == "failed":
        raise AIError(str(data.get("error") or "模型返回失败"))
    parts: list[str] = []
    for item in data.get("output", []):
        if item.get("type") != "message":
            continue
        for block in item.get("content", []):
            if block.get("type") in ("output_text", "text") and block.get("text"):
                parts.append(block["text"])
    if not parts:
        if data.get("output_text"):
            return data["output_text"]
        raise AIError("模型没有返回文本内容")
    return "\n".join(parts).strip()
