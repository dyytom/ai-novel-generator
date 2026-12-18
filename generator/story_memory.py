"""Structured long-form continuity memory and prompt assembly."""
from __future__ import annotations

import json
import re
from collections.abc import Sequence
from typing import Any, Callable

MAX_MEMORY_CHAPTERS = 12
MAX_CHAPTER_CHARS = 5000


def _chapter_excerpt(content: str, limit: int = MAX_CHAPTER_CHARS) -> str:
    content = content.strip()
    if len(content) <= limit:
        return content
    tail_size = min(1200, limit // 4)
    head_size = limit - tail_size
    return content[:head_size] + "\n……（中间内容省略）……\n" + content[-tail_size:]


def build_story_memory_prompt(*, title: str, genre: str, premise: str, world_setting: str,
                               characters: str, outline: str, existing_memory: str,
                               chapters: Sequence[dict[str, Any]]) -> str:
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


def build_chapter_analysis_prompt(chapter_number: int, content: str) -> str:
    return f"""你是长篇小说连续性编辑。仅根据以下第{chapter_number}章正文提取结构化记忆，不要臆造。
只输出一个合法 JSON 对象，不要 Markdown 代码围栏，字段必须完整：
{{
  "summary": "本章摘要（100-300字）",
  "character_states": [{{"name":"人物名","state":"本章结束时状态/变化"}}],
  "relationships": [{{"character_a":"人物A","character_b":"人物B","relationship_type":"关系类型","affinity_status":"好感/态度","faction_status":"阵营关系","notes":"变化说明"}}],
  "foreshadowing_added": [{{"content":"新埋伏笔内容"}}],
  "foreshadowing_resolved": [{{"content":"本章明确回收的伏笔内容"}}],
  "world_rules": [{{"rule_text":"本章明确揭示且可复用的硬规则","category":"类别"}}]
}}
没有对应信息时使用空数组。relationship 只记录本章新增或明确变化的关系；伏笔回收必须能在正文中找到明确依据。
正文：
{content}"""


def parse_chapter_analysis(raw: str) -> dict[str, Any]:
    """Parse and validate model-produced JSON, tolerating a fenced JSON response."""
    text = raw.strip()
    match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.S | re.I)
    if match:
        text = match.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("章节记忆提取结果不是有效 JSON。")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict) or not isinstance(data.get("summary"), str) or not data["summary"].strip():
        raise ValueError("章节记忆提取结果缺少有效 summary。")
    for key in ("character_states", "relationships", "foreshadowing_added",
                "foreshadowing_resolved", "world_rules"):
        if not isinstance(data.get(key, []), list):
            raise ValueError(f"章节记忆字段 {key} 必须是数组。")
        data.setdefault(key, [])
    return data


def extract_chapter_analysis(chapter_number: int, content: str,
                             generate_fn: Callable[..., str]) -> dict[str, Any]:
    prompt = build_chapter_analysis_prompt(chapter_number, content)
    raw = generate_fn(prompt, system_prompt="你只负责忠实提取小说事实并返回合法 JSON。")
    return parse_chapter_analysis(raw)


def persist_chapter_analysis(project_id: int, chapter_number: int,
                             analysis: dict[str, Any], db_path: str | None = None) -> None:
    """Persist one extracted chapter snapshot and apply relationship/rule/foreshadowing changes."""
    from generator.storage import (
        create_foreshadowing, create_world_rule, list_foreshadowing,
        save_chapter_summary, update_foreshadowing, upsert_character_relationship,
    )

    save_chapter_summary(project_id, chapter_number, analysis["summary"],
                         {item.get("name", ""): item.get("state", "")
                          for item in analysis.get("character_states", []) if item.get("name")}, db_path)
    for item in analysis.get("relationships", []):
        if item.get("character_a") and item.get("character_b") and item.get("relationship_type"):
            upsert_character_relationship(
                project_id, item["character_a"], item["character_b"], item["relationship_type"],
                item.get("affinity_status", ""), item.get("faction_status", ""),
                chapter_number, item.get("notes", ""), db_path)
    from generator.storage import list_world_rules
    known_rules = {row["rule_text"] for row in list_world_rules(project_id, db_path)}
    for item in analysis.get("world_rules", []):
        rule = item.get("rule_text", "").strip()
        if rule and rule not in known_rules:
            create_world_rule(project_id, rule, item.get("category", "硬设定"), True, 0, db_path)
            known_rules.add(rule)
    for item in analysis.get("foreshadowing_added", []):
        text = item.get("content", "").strip()
        if text and not any(row["content"] == text for row in list_foreshadowing(project_id, db_path)):
            create_foreshadowing(project_id, text, chapter_number, db_path)
    open_items = list_foreshadowing(project_id, db_path, open_only=True)
    for resolved in analysis.get("foreshadowing_resolved", []):
        needle = resolved.get("content", "").strip()
        if not needle:
            continue
        match = next((row for row in open_items
                      if needle == row["content"] or needle in row["content"] or row["content"] in needle), None)
        if match:
            update_foreshadowing(match["id"], match["content"], "resolved", chapter_number, db_path)
            open_items.remove(match)


def build_next_chapter_context(project_id: int, previous_chapter_content: str = "",
                               db_path: str | None = None) -> str:
    """Assemble rules, relationship state, open clues, five summaries and previous ending."""
    from generator.storage import (list_character_relationships, list_chapter_summaries,
                                   list_foreshadowing, list_world_rules)

    rules = list_world_rules(project_id, db_path)
    relationships = list_character_relationships(project_id, db_path)
    clues = list_foreshadowing(project_id, db_path, open_only=True)
    summaries = list_chapter_summaries(project_id, db_path, limit=5)
    rule_text = "\n".join(
        f"- [{r['category']}] {r['rule_text']}" for r in rules if r["is_locked"]
    ) or "（暂无已锁定规则）"
    relation_text = "\n".join(
        f"- {r['character_a']} ↔ {r['character_b']}：{r['relationship_type']}；"
        f"态度：{r['affinity_status'] or '未记录'}；阵营：{r['faction_status'] or '未记录'}；"
        f"最近变化：第{r['last_changed_chapter']}章"
        for r in relationships
    ) or "（暂无关系记录）"
    clue_text = "\n".join(
        f"- {r['content']}（埋设于第{r['planted_chapter']}章）" for r in clues
    ) or "（暂无未回收伏笔）"
    summary_text = "\n".join(
        f"- 第{r['chapter_number']}章：{r['summary']}" for r in summaries
    ) or "（暂无章节摘要）"
    latest_states: dict[str, str] = {}
    for item in summaries:
        for name, state in item.get("character_states", {}).items():
            latest_states[name] = state
    state_text = "\n".join(f"- {name}：{state}" for name, state in latest_states.items()) or "（暂无人物状态记录）"
    ending = previous_chapter_content.strip()[-1800:] if previous_chapter_content else "这是故事开端。"
    return f"""【世界观硬规则（必须遵守）】
{rule_text}

【人物关系】
{relation_text}

【人物状态（按最近章节更新）】
{state_text}

【尚未回收的伏笔】
{clue_text}

【最近五章摘要】
{summary_text}

【上一章结尾】
{ending}
"""


def build_story_memory_context(project_id: int, previous_chapter_content: str = "",
                               db_path: str | None = None) -> str:
    """Alias retained for callers that prefer the story-memory naming."""
    return build_next_chapter_context(project_id, previous_chapter_content, db_path)
