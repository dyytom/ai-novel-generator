"""Structured long-form memory extraction and next-chapter context assembly."""
from __future__ import annotations

import json
import re
from typing import Any

from generator.storage import (
    add_foreshadowing, list_character_relationships, list_chapter_summaries,
    list_foreshadowing, list_world_rules, save_chapter_summary,
    update_foreshadowing, upsert_character_relationship,
)


def extraction_prompt(chapter_number: int, content: str) -> str:
    return f"""请严格依据以下第{chapter_number}章正文，提取小说连续性记忆。只输出一个 JSON 对象，不要 Markdown 代码围栏。
结构：
{{
  "summary": "本章摘要",
  "character_states": {{"人物名": "本章结束时状态变化或当前状态"}},
  "relationships": [{{"character_a":"人物A","character_b":"人物B","relationship_type":"关系","affinity_status":"好感状态","faction_status":"阵营状态"}}],
  "new_foreshadowing": ["本章新埋设的伏笔"],
  "resolved_foreshadowing": ["本章明确回收的既有伏笔"]
}}
没有内容的数组或对象请返回空值。不要把推测写成事实。

正文：
{content}
"""


def parse_extraction(raw: str) -> dict[str, Any]:
    text = raw.strip()
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text, flags=re.I)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("记忆提取结果不是有效 JSON。")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict) or not isinstance(data.get("summary", ""), str):
        raise ValueError("记忆提取 JSON 缺少有效 summary。")
    for key in ("character_states", "relationships", "new_foreshadowing", "resolved_foreshadowing"):
        if key not in data:
            data[key] = {} if key == "character_states" else []
    if not isinstance(data["character_states"], dict):
        raise ValueError("character_states 必须是 JSON 对象。")
    for key in ("relationships", "new_foreshadowing", "resolved_foreshadowing"):
        if not isinstance(data[key], list):
            raise ValueError(f"{key} 必须是数组。")
    return data


def persist_chapter_analysis(project_id: int, chapter_number: int,
                             analysis: dict[str, Any], db_path=None) -> None:
    save_chapter_summary(project_id, chapter_number, analysis.get("summary", ""),
                         analysis.get("character_states", {}), db_path)
    for rel in analysis.get("relationships", []):
        if not isinstance(rel, dict):
            continue
        a, b = rel.get("character_a", ""), rel.get("character_b", "")
        if a and b:
            upsert_character_relationship(
                project_id, a, b, rel.get("relationship_type", ""),
                rel.get("affinity_status", ""), rel.get("faction_status", ""),
                chapter_number, db_path,
            )
    for item in analysis.get("new_foreshadowing", []):
        if isinstance(item, str) and item.strip():
            add_foreshadowing(project_id, item, chapter_number, db_path)
    open_items = list_foreshadowing(project_id, db_path)
    for resolved in analysis.get("resolved_foreshadowing", []):
        if not isinstance(resolved, str):
            continue
        for item in open_items:
            if item["status"] == "open" and (
                resolved.strip() == item["content"] or resolved.strip() in item["content"]
                or item["content"] in resolved.strip()
            ):
                update_foreshadowing(item["id"], "resolved", chapter_number, db_path)
                break


def build_next_chapter_context(project_id: int, chapters: list[dict[str, Any]],
                               db_path=None, summary_limit: int = 5) -> str:
    rules = list_world_rules(project_id, db_path)
    relationships = list_character_relationships(project_id, db_path)
    foreshadowing = [x for x in list_foreshadowing(project_id, db_path) if x["status"] == "open"]
    summaries = list_chapter_summaries(project_id, summary_limit, db_path)
    previous = chapters[-1] if chapters else None
    rules_text = "\n".join(f"- [{r['category']}] {r['rule_text']}" for r in rules if r["is_locked"]) or "（暂无锁定规则）"
    relations_text = "\n".join(
        f"- {r['character_a']} ↔ {r['character_b']}：{r['relationship_type']}；好感：{r['affinity_status']}；阵营：{r['faction_status']}（第{r['last_changed_chapter']}章更新）"
        for r in relationships
    ) or "（暂无人物关系记录）"
    foreshadow_text = "\n".join(
        f"- {x['content']}（第{x['planted_chapter']}章埋设）" for x in foreshadowing
    ) or "（暂无未回收伏笔）"
    summary_text = "\n".join(f"- 第{x['chapter_number']}章：{x['summary']}" for x in summaries) or "（暂无章节摘要）"
    tail = previous["content"].strip()[-1800:] if previous else "这是故事开端。"
    return f"""【世界观硬规则（不可违反）】
{rules_text}

【人物关系与状态】
{relations_text}

【尚未回收的伏笔】
{foreshadow_text}

【最近 {summary_limit} 章摘要】
{summary_text}

【上一章结尾】
{tail}
"""


def analysis_system_prompt() -> str:
    return "你是严谨的小说连续性编辑。只提取正文明确出现的信息，禁止臆造。"
