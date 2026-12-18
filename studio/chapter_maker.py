"""4-stage novel generation pipeline with continuity memory & checkpoint resume."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .config import LLMConfig
from .memory_store import NovelProjectStore, extract_json_block
from .model_api import LLMClient

ProgressCallback = Callable[[str, int, int], None]


class NovelPipeline:
    """Orchestrates: 1) Story Bible -> 2) Outline -> 3) Chapters -> 4) Rolling Summary & State."""

    def __init__(self, store: NovelProjectStore, config: LLMConfig):
        self.store = store
        self.config = config
        self.client = LLMClient(config)

    def _sync_usage(self, data: Dict[str, Any]) -> None:
        u = data.setdefault(
            "usage",
            {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "calls": 0},
        )
        cur = self.client.usage.to_dict()
        for k in ("prompt_tokens", "completion_tokens", "total_tokens", "calls"):
            u[k] = u.get(k, 0) + cur[k]
        self.client.usage.prompt_tokens = 0
        self.client.usage.completion_tokens = 0
        self.client.usage.total_tokens = 0
        self.client.usage.calls = 0

    def generate_bible(self) -> Dict[str, Any]:
        data = self.store.load()
        prompt = (
            "请为一部中文小说生成结构化世界观与核心人设（严格返回 JSON 对象，不要附加说明）。\n"
            f"书名：{data['title']}\n"
            f"类型：{data['genre']}\n"
            f"关键词：{', '.join(data['keywords'])}\n"
            f"风格要求：{data.get('style_notes') or '强画面感、节奏紧凑、伏笔清晰'}\n"
            "JSON 字段：worldview(字符串), tone(字符串), main_conflict(字符串), "
            "characters(数组，每项含 name, role, traits, status), foreshadowing(字符串数组)。"
        )
        raw = self.client.chat(
            [
                {"role": "system", "content": "你是资深长篇小说总策划，只输出合法 JSON。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            task_hint="bible",
        )
        try:
            bible = extract_json_block(raw)
        except Exception:
            bible = {
                "worldview": raw,
                "tone": data.get("style_notes", ""),
                "main_conflict": "",
                "characters": [],
                "foreshadowing": [],
            }
        data["story_bible"] = bible
        states = data.setdefault("character_states", {})
        for c in bible.get("characters") or []:
            if c.get("name"):
                states[c["name"]] = c.get("status", "初始状态")
        self._sync_usage(data)
        self.store.save(data)
        return data

    def generate_outline(self) -> Dict[str, Any]:
        data = self.store.load()
        if not data.get("story_bible"):
            data = self.generate_bible()
        bible = data["story_bible"]
        n = data["num_chapters"]
        prompt = (
            f"基于以下设定，为《{data['title']}》规划共 {n} 章的分章大纲（严格返回 JSON 数组）。\n"
            f"世界观：{bible.get('worldview', '')}\n"
            f"核心冲突：{bible.get('main_conflict', '')}\n"
            f"每项包含：chapter(整数 1..{n}), title(章节标题), goal(本章核心剧情), hook(章末悬念钩子)。"
        )
        raw = self.client.chat(
            [
                {"role": "system", "content": "你是资深网文大纲架构师，只输出合法 JSON 数组。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            task_hint="outline",
        )
        try:
            outline = extract_json_block(raw)
            if not isinstance(outline, list):
                raise ValueError("outline is not a list")
        except Exception:
            outline = [
                {
                    "chapter": i,
                    "title": f"第{i}章",
                    "goal": "推进主线剧情",
                    "hook": "留下悬念",
                }
                for i in range(1, n + 1)
            ]
        data["outline"] = outline[:n]
        self._sync_usage(data)
        self.store.save(data)
        return data

    def generate_single_chapter(self, chapter_num: int, guidance: str = "") -> Dict[str, Any]:
        data = self.store.load()
        if not data.get("outline"):
            data = self.generate_outline()

        outline_item = next(
            (o for o in data["outline"] if int(o.get("chapter", 0)) == chapter_num), None
        )
        ch_title = (outline_item or {}).get("title") or f"第{chapter_num}章"
        ch_goal = (outline_item or {}).get("goal") or "承接前文推进主线冲突"
        ch_hook = (outline_item or {}).get("hook") or "章末留下反转悬念"

        context = self.store.build_continuity_context(data, chapter_num)
        prompt = (
            f"{context}\n\n"
            "【本章写作任务】\n"
            f"章节：{ch_title}\n"
            f"目标字数：约 {data['words_per_chapter']} 字\n"
            f"核心剧情：{ch_goal}\n"
            f"章末钩子：{ch_hook}\n"
            f"额外指导：{guidance or '保持细腻动作描写与自然对话，避免总结式说教。'}\n\n"
            "请直接输出本章完整正文（不要输出标题以外的解释文字）："
        )
        content = self.client.chat(
            [
                {
                    "role": "system",
                    "content": "你是一位高水准中文长篇小说作家，严格遵守设定与人物状态连贯性。",
                },
                {"role": "user", "content": prompt},
            ],
            task_hint="chapter",
        )
        self.store.save_chapter_text(chapter_num, ch_title, content)
        data.setdefault("chapters", {})[str(chapter_num)] = {
            "chapter": chapter_num,
            "title": ch_title,
            "content": content,
            "word_count": len(content),
        }

        sum_prompt = (
            f"请阅读《{data['title']}》{ch_title} 正文，提取 150 字以内客观剧情摘要和人物最新状态（严格返回 JSON 对象）：\n"
            "字段：summary(字符串), character_updates(字典: 人物名->最新状态), new_foreshadowing(字符串)。\n\n"
            f"正文：\n{content[:3500]}"
        )
        raw_sum = self.client.chat(
            [
                {"role": "system", "content": "你是剧情连贯性审稿编辑，只输出合法 JSON。"},
                {"role": "user", "content": sum_prompt},
            ],
            temperature=0.3,
            max_tokens=600,
            task_hint="summary",
        )
        try:
            parsed_sum = extract_json_block(raw_sum)
            data.setdefault("summaries", {})[str(chapter_num)] = parsed_sum.get(
                "summary", content[:140]
            )
            updates = parsed_sum.get("character_updates") or {}
            if isinstance(updates, dict):
                data.setdefault("character_states", {}).update(updates)
        except Exception:
            data.setdefault("summaries", {})[str(chapter_num)] = content[:140]

        self._sync_usage(data)
        self.store.save(data)
        return data

    def run_full_pipeline(
        self, resume: bool = True, progress_cb: Optional[ProgressCallback] = None
    ) -> Dict[str, Any]:
        data = self.store.load()
        total_steps = data["num_chapters"] + 2
        step = 0

        if not (resume and data.get("story_bible")):
            if progress_cb:
                progress_cb("正在生成世界观与核心人设（Story Bible）...", step, total_steps)
            data = self.generate_bible()
        step += 1

        if not (resume and data.get("outline")):
            if progress_cb:
                progress_cb("正在规划分章大纲...", step, total_steps)
            data = self.generate_outline()
        step += 1

        for ch_num in range(1, data["num_chapters"] + 1):
            if resume and str(ch_num) in (data.get("chapters") or {}):
                step += 1
                continue
            if progress_cb:
                progress_cb(
                    f"正在生成第 {ch_num}/{data['num_chapters']} 章并同步连贯记忆...",
                    step,
                    total_steps,
                )
            data = self.generate_single_chapter(ch_num)
            step += 1

        self.store.export_merged(data, fmt="txt")
        self.store.export_merged(data, fmt="md")
        if progress_cb:
            progress_cb("全部章节生成并导出完成！", total_steps, total_steps)
        return data


def save_chapter(content: str, index: int) -> Path:
    """Backward-compatible v0.1 helper: save one chapter under the novels directory."""
    output_dir = Path("novels")
    output_dir.mkdir(parents=True, exist_ok=True)
    chapter_file = output_dir / f"chapter_{index:02d}.md"
    chapter_file.write_text(content, encoding="utf-8")
    return chapter_file


def merge_chapters(total: int) -> None:
    """Backward-compatible v0.1 helper: merge chapter Markdown files in groups of ten."""
    output_dir = Path("novels")
    output_dir.mkdir(parents=True, exist_ok=True)
    for group in range(1, (total // 10) + 2):
        start = (group - 1) * 10 + 1
        end = min(group * 10, total)
        chapter_files = [
            output_dir / f"chapter_{index:02d}.md"
            for index in range(start, end + 1)
            if (output_dir / f"chapter_{index:02d}.md").is_file()
        ]
        if chapter_files:
            merged_file = output_dir / f"{group * 10}_chapters.txt"
            with merged_file.open("w", encoding="utf-8") as merged:
                for chapter_file in chapter_files:
                    merged.write(chapter_file.read_text(encoding="utf-8") + "\n---\n")

    if total >= 100:
        chapter_files = [
            output_dir / f"chapter_{index:02d}.md"
            for index in range(1, 101)
            if (output_dir / f"chapter_{index:02d}.md").is_file()
        ]
        with (output_dir / "100_chapters.txt").open("w", encoding="utf-8") as merged:
            for chapter_file in chapter_files:
                merged.write(chapter_file.read_text(encoding="utf-8") + "\n---\n")


def save_and_merge_chapters(
    chapters: List[str], output_dir: Path, title: str = "novel"
) -> Path:
    """Backward-compatible helper retained from v0.1 API."""
    output_dir.mkdir(parents=True, exist_ok=True)
    merged = []
    for idx, text in enumerate(chapters, 1):
        (output_dir / f"chapter_{idx:03d}.txt").write_text(text, encoding="utf-8")
        merged.append(f"第{idx}章\n\n{text}\n")
    out_file = output_dir / f"{title}_merged.txt"
    out_file.write_text("\n".join(merged), encoding="utf-8")
    return out_file
