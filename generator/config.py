"""Unified configuration & provider presets for AI Novel Generator."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict

PROVIDER_PRESETS: Dict[str, Dict[str, str]] = {
    "demo": {
        "label": "离线演示模式（免 API Key 测试全流程）",
        "base_url": "",
        "model": "demo-mock-v1",
    },
    "deepseek": {
        "label": "DeepSeek 官方 API",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "siliconflow": {
        "label": "硅基流动 SiliconFlow",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "Qwen/Qwen2.5-7B-Instruct",
    },
    "qwen": {
        "label": "阿里通义千问 DashScope",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "gemini": {
        "label": "Google Gemini (OpenAI 兼容接口)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
    },
    "openai": {
        "label": "OpenAI 官方 API",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "ollama": {
        "label": "本地 Ollama",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5:7b",
    },
}


@dataclass
class LLMConfig:
    provider: str = "demo"
    api_key: str = ""
    base_url: str = ""
    model: str = "demo-mock-v1"
    temperature: float = 0.78
    max_tokens: int = 3200
    timeout: int = 90
    max_retries: int = 3

    def to_public_dict(self) -> Dict[str, object]:
        data = asdict(self)
        key = self.api_key or ""
        data["api_key_masked"] = (key[:4] + "..." + key[-4:]) if len(key) > 10 else ("***" if key else "")
        data["has_api_key"] = bool(key)
        data.pop("api_key", None)
        return data


def _load_dotenv(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def load_config(project_root: Path | None = None) -> LLMConfig:
    root = project_root or Path.cwd()
    _load_dotenv(root / ".env")
    cfg = LLMConfig()

    cfg_file = root / "config.json"
    if cfg_file.is_file():
        try:
            saved = json.loads(cfg_file.read_text(encoding="utf-8"))
            for field in ("provider", "api_key", "base_url", "model", "temperature", "max_tokens", "timeout", "max_retries"):
                if field in saved and saved[field] not in (None, ""):
                    setattr(cfg, field, saved[field])
        except Exception:
            pass

    # Environment variables take precedence
    if os.getenv("LLM_PROVIDER"):
        cfg.provider = os.getenv("LLM_PROVIDER", cfg.provider).strip().lower()
    if os.getenv("LLM_API_KEY"):
        cfg.api_key = os.getenv("LLM_API_KEY", cfg.api_key).strip()
    if os.getenv("LLM_BASE_URL"):
        cfg.base_url = os.getenv("LLM_BASE_URL", cfg.base_url).strip()
    if os.getenv("LLM_MODEL"):
        cfg.model = os.getenv("LLM_MODEL", cfg.model).strip()

    # Fill preset defaults when base_url / model not explicitly set
    preset = PROVIDER_PRESETS.get(cfg.provider)
    if preset:
        if not cfg.base_url:
            cfg.base_url = preset["base_url"]
        if not cfg.model or (cfg.provider != "demo" and cfg.model == "demo-mock-v1"):
            cfg.model = preset["model"]

    return cfg


def save_config(cfg: LLMConfig, project_root: Path | None = None) -> Path:
    root = project_root or Path.cwd()
    cfg_file = root / "config.json"
    cfg_file.write_text(json.dumps(asdict(cfg), ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg_file
