"""OpenAI-compatible LLM client with retry, token tracking, and built-in offline demo mode."""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import requests
from dotenv import load_dotenv

from .config import LLMConfig

load_dotenv()


@dataclass
class UsageStats:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    calls: int = 0

    def add(self, prompt_t: int, completion_t: int) -> None:
        self.prompt_tokens += int(prompt_t)
        self.completion_tokens += int(completion_t)
        self.total_tokens = self.prompt_tokens + self.completion_tokens
        self.calls += 1

    def to_dict(self) -> Dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "calls": self.calls,
        }


class LLMClient:
    """Unified client supporting any OpenAI-compatible chat/completions API + offline demo mode."""

    def __init__(self, config: LLMConfig):
        self.config = config
        self.usage = UsageStats()

    def test_connection(self) -> Tuple[bool, str]:
        if self.config.provider == "demo":
            return True, "离线演示模式已就绪（无需 API Key，可直接体验完整四步写作流水线）"
        if not self.config.base_url:
            return False, "请先填写 API Base URL"
        if self.config.provider != "ollama" and not self.config.api_key:
            return False, "请先填写 API Key"
        try:
            reply = self.chat(
                [
                    {"role": "system", "content": "Reply with OK only."},
                    {"role": "user", "content": "ping"},
                ],
                max_tokens=16,
                temperature=0.0,
            )
            return True, f"连接成功！模型 {self.config.model} 响应正常：{reply.strip()[:40]}"
        except Exception as exc:
            return False, f"连接失败：{exc}"

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        task_hint: str = "general",
    ) -> str:
        if self.config.provider == "demo":
            text = self._mock_response(messages, task_hint=task_hint)
            self.usage.add(max(80, len(str(messages)) // 4), max(120, len(text) // 2))
            return text

        url = self.config.base_url.rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        payload = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature if temperature is None else temperature,
            "max_tokens": self.config.max_tokens if max_tokens is None else max_tokens,
        }

        last_err: Optional[Exception] = None
        for attempt in range(max(1, self.config.max_retries)):
            try:
                resp = requests.post(
                    url, headers=headers, json=payload, timeout=self.config.timeout
                )
                if resp.status_code >= 400:
                    raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:240]}")
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                usage = data.get("usage", {})
                self.usage.add(
                    usage.get("prompt_tokens", 0),
                    usage.get("completion_tokens", 0),
                )
                return content.strip()
            except Exception as exc:
                last_err = exc
                if attempt < self.config.max_retries - 1:
                    time.sleep(min(8, 2**attempt))
        raise RuntimeError(f"模型调用失败（已重试 {self.config.max_retries} 次）：{last_err}")

    def _mock_response(self, messages: List[Dict[str, str]], task_hint: str) -> str:
        user_msg = messages[-1]["content"] if messages else ""
        if task_hint == "bible":
            return json.dumps(
                {
                    "worldview": "一座建立在旧时代遗迹之上的雾海浮城，灵气与机械齿轮并存，时间裂隙每隔七日开启一次。",
                    "tone": "节奏紧凑、画面感强、克制悬疑与热血反转并存",
                    "main_conflict": "主角意外继承一枚能回溯三分钟记忆的残缺怀表，必须在城邦崩塌前查明失踪案真相。",
                    "characters": [
                        {
                            "name": "沈砚",
                            "role": "主角",
                            "traits": "冷静克制、观察力敏锐、左腕戴旧铜怀表",
                            "status": "刚发现怀表异变，身处旧钟楼",
                        },
                        {
                            "name": "林知微",
                            "role": "搭档",
                            "traits": "古籍修复师、行事果断、熟悉地下档案库",
                            "status": "持有半张城邦秘图",
                        },
                        {
                            "name": "周明远",
                            "role": "反派/幕后棋手",
                            "traits": "城邦议会档案官、笑面虎、掌控钟楼密钥",
                            "status": "暗中封锁旧城区",
                        },
                    ],
                    "foreshadowing": [                        "残缺怀表背面的编号 07",
                        "钟楼地下第三层被抹去的年份",
                        "失踪工匠留下的半句口信",
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        if task_hint == "outline":
            m = re.search(r"共\s*(\d+)\s*章", user_msg)
            n = int(m.group(1)) if m else 3
            items = []
            arc_templates = [
                ("雨夜钟楼的异响", "沈砚在旧钟楼修表时触发怀表回溯，目击神秘人潜入档案室。"),
                ("半张残图的交易", "林知微现身揭露失踪案线索，两人在雾港茶楼遭遇周明远眼线截杀。"),
                ("地下三层的真相", "沈砚用回溯三分钟破解机关，打开密室发现编号 07 的真正含义。"),
                ("雾海警报拉响", "周明远提前启动封城令，主角团必须在七日裂隙闭合前突围。"),
                ("逆转时刻", "钟楼顶端最终对峙，沈砚以代价换取真相公之于众，埋下下一卷悬念。"),
            ]
            for i in range(1, n + 1):
                t, goal = arc_templates[(i - 1) % len(arc_templates)]
                items.append(
                    {
                        "chapter": i,
                        "title": f"第{i}章 {t}",
                        "goal": goal,
                        "hook": f"第{i}章结尾留下的关键反转与悬念钩子。",
                    }
                )
            return json.dumps(items, ensure_ascii=False, indent=2)
        if task_hint == "summary":
            return json.dumps(
                {
                    "summary": "本章推进了主线线索，沈砚与林知微确认了钟楼与编号 07 的直接关联，并在危机中保住关键证物。",
                    "character_updates": {
                        "沈砚": "已掌握怀表三分钟回溯的触发条件，但察觉每次使用都会消耗体温",
                        "林知微": "与沈砚正式结盟，准备潜入城邦地下档案库",
                    },
                    "new_foreshadowing": "密室门缝里掉出的旧银徽章",
                },
                ensure_ascii=False,
                indent=2,
            )
        m = re.search(r"第\s*(\d+)\s*章", user_msg)
        ch = int(m.group(1)) if m else 1
        return (
            "雨点顺着旧钟楼的青铜檐角不断砸落，雾气在街灯下泛起一层淡黄的光晕。\n\n"
            f"沈砚把左腕那枚铜壳怀表贴近耳畔。指针原本已经停摆了三年，此刻却在第{ch}次钟声余韵里突然逆着刻度跳动了三格。"
            "桌案上的茶水倒流回壶嘴，门外本该已经远去的脚步声竟重新停在了木门之外。\n\n"
            "“别开灯。”门缝后传来林知微压低的声音，她把半张泛黄的城邦残图塞进桌底，"
            "“周明远的人刚封了南侧渡口，他们找的就是你手里那块编号零七的表。”\n\n"
            "沈砚指尖按住微凉的表盖，脑海里迅速把前情线索串成一线。三分钟的时间窗口正在一秒秒倒数，"
            "窗外雾海深处亮起一道不属于巡逻艇的暗红信号灯——留给他们翻盘的机会，只有这一次。"
        )


def generate_chapter(prompt: str, index: int = 1, config: Optional[LLMConfig] = None) -> str:
    """Backward-compatible helper retained from v0.1 API."""
    from .config import load_config

    cfg = config or load_config()
    client = LLMClient(cfg)
    return client.chat(
        [
            {"role": "system", "content": "你是一位擅长强节奏与画面感的中文长篇小说作家。"},
            {"role": "user", "content": f"请撰写第{index}章正文。\n{prompt}"},
        ],
        task_hint="chapter",
    )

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
        payload = response.json()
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
