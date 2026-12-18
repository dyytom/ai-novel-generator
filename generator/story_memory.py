"""Prompt construction for long-form novel continuity memory."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

MAX_MEMORY_CHAPTERS = 12
MAX_CHAPTER_CHARS = 5000


def _chapter_excerpt(content: str, limit: int = MAX_CHAPTER_CHARS) -> str:
    """Keep both the opening context and latest developments of long chapters."""
    content = content.strip()
    if len(content) <= limit:
        return content
    tail_size = min(1200, limit // 4)
    head_size = limit - tail_size
    return content[:head_size] + "\n……（中间内容省略）……\n" + content[-tail_size:]


def build_story_memory_prompt(
    *,
    title: str,
    genre: str,
    premise: str,
    world_setting: str,
    characters: str,
    outline: str,
    existing_memory: str,
    chapters: Sequence[dict[str, Any]],
) -> str:
    """Build a bounded, continuity-focused prompt from the latest saved chapters."""
    recent_chapters = chapters[-MAX_MEMORY_CHAPTERS:]
    source = "\n\n".join(
        f"第{item['chapter_number']}章：\n{_chapter_excerpt(item['content'])}"
        for item in recent_chapters
    )
    return f"""请为长篇小说《{title}》更新一份可供后续章节使用的连续性记忆。
题材：{genre}
核心创意：{premise}
世界观：{world_setting}
人物设定：{characters}
故事大纲：{outline}
已有记忆（如有，请在保留仍有效信息的基础上更新）：
{existing_memory}
最近章节正文（最多提供最近{MAX_MEMORY_CHAPTERS}章；超长章节保留开头与结尾）：
{source}

请用中文按以下标题输出，明确区分已发生事实与推测，不要擅自添加原文没有的事实：
## 当前剧情摘要
## 人物状态与关系变化
## 已确认的世界规则与重要设定
## 尚未解决的冲突与伏笔
## 下一阶段需要保持的连续性
对于已发生的重要事件、人物关系变化和未回收伏笔，请尽量标明对应章节。若新章节与旧记忆冲突，以最新正文为准，并指出需要修正的旧信息。
内容务必具体、简洁、可直接用于后续章节创作。"""
