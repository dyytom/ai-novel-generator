"""OpenAI-compatible chat completion client used by the novel generator.

Configure it with NOVEL_API_KEY, NOVEL_BASE_URL and NOVEL_MODEL.
The default endpoint and model target DeepSeek's OpenAI-compatible API.
"""
from __future__ import annotations

import os
from typing import Any

import requests


DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_TIMEOUT = 120


class ModelAPIError(RuntimeError):
    """Raised when the configured language model cannot generate a response."""


def _get_config() -> tuple[str, str, str, int]:
    api_key = os.getenv("NOVEL_API_KEY", "").strip()
    if not api_key:
        raise ModelAPIError(
            "未配置 NOVEL_API_KEY。请复制 .env.example 为 .env，填写模型服务商提供的 API Key。"
        )

    base_url = os.getenv("NOVEL_BASE_URL", DEFAULT_BASE_URL).strip().rstrip("/")
    model = os.getenv("NOVEL_MODEL", DEFAULT_MODEL).strip()
    try:
        timeout = int(os.getenv("NOVEL_TIMEOUT", str(DEFAULT_TIMEOUT)))
    except ValueError as exc:
        raise ModelAPIError("NOVEL_TIMEOUT 必须是整数秒数。") from exc

    if not base_url:
        raise ModelAPIError("NOVEL_BASE_URL 不能为空。")
    if not model:
        raise ModelAPIError("NOVEL_MODEL 不能为空。")
    if timeout <= 0:
        raise ModelAPIError("NOVEL_TIMEOUT 必须大于 0。")

    return api_key, base_url, model, timeout


def generate_text(prompt: str, *, system_prompt: str | None = None) -> str:
    """Generate text through an OpenAI-compatible /chat/completions endpoint."""
    if not prompt or not prompt.strip():
        raise ValueError("prompt 不能为空。")

    api_key, base_url, model, timeout = _get_config()
    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    try:
        response = requests.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={"model": model, "messages": messages, "temperature": 0.8},
            timeout=timeout,
        )
        response.raise_for_status()
        payload: dict[str, Any] = response.json()
    except requests.Timeout as exc:
        raise ModelAPIError(f"模型请求超时（{timeout} 秒）。请稍后重试或调整 NOVEL_TIMEOUT。") from exc
    except requests.RequestException as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status:
            raise ModelAPIError(f"模型服务请求失败（HTTP {status}）。请检查 API 地址、Key 和额度。") from exc
        raise ModelAPIError("无法连接模型服务。请检查网络和 NOVEL_BASE_URL。") from exc
    except ValueError as exc:
        raise ModelAPIError("模型服务返回了无法解析的 JSON。") from exc

    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ModelAPIError("模型服务响应格式不符合 OpenAI Chat Completions 规范。") from exc

    if not isinstance(content, str) or not content.strip():
        raise ModelAPIError("模型返回了空内容，请重试或更换模型。")
    return content.strip()


def generate_chapter(prompt: str, index: int) -> str:
    """Generate one novel chapter with a consistent writing instruction."""
    system_prompt = (
        "你是一位专业的中文网络小说作家。请根据用户提供的设定创作连贯、具体、有画面感的章节。"
        "保持人物性格和世界观一致，不要复述提示词，不要输出创作说明。"
    )
    chapter_prompt = f"{prompt}\n请写出第{index}章的完整正文，包含合适的章节标题。"
    return generate_text(chapter_prompt, system_prompt=system_prompt)
