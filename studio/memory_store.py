"""Persistent project state & rolling continuity context builder."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List


def slugify_project_id(title: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", title.strip()).strip("_")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return f"{cleaned[:24] or 'novel'}_{stamp}"


def extract_json_block(text: str) -> Any:
    """Robustly parse JSON from LLM output (raw JSON, fenced code block, or embedded object/array)."""
    text = text.strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    for pattern in (r"```json\s*([\s\S]*?)```", r"```\s*([\s\S]*?)```"):
        m = re.search(pattern, text)
        if m:
            try:
                return json.loads(m.group(1).strip())
            except Exception:
                pass
    for open_c, close_c in (("{", "}"), ("[", "]")):
        s = text.find(open_c)
        e = text.rfind(close_c)
        if s != -1 and e > s:
            try:
                return json.loads(text[s : e + 1])
            except Exception:
                pass
    raise ValueError("无法从模型输出中解析有效 JSON")


class NovelProjectStore:
    """Manages a single novel project's files, Story Bible, outline, summaries, and chapters."""

    def __init__(self, base_dir: Path, project_id: str):
        self.project_dir = base_dir / project_id
        self.chapters_dir = self.project_dir / "chapters"
        self.project_dir.mkdir(parents=True, exist_ok=True)
        self.chapters_dir.mkdir(parents=True, exist_ok=True)
        self.meta_file = self.project_dir / "project.json"

    def exists(self) -> bool:
        return self.meta_file.is_file()

    def load(self) -> Dict[str, Any]:
        return json.loads(self.meta_file.read_text(encoding="utf-8"))

    def save(self, data: Dict[str, Any]) -> None:
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self.meta_file.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def create(
        self,
        title: str,
        genre: str,
        keywords: List[str],
        num_chapters: int = 5,
        words_per_chapter: int = 1500,
        style_notes: str = "",
    ) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "id": self.project_dir.name,
            "title": title.strip() or "未命名小说",
            "genre": genre.strip() or "都市悬疑",
            "keywords": [k.strip() for k in keywords if k.strip()],
            "num_chapters": max(1, min(50, int(num_chapters))),
            "words_per_chapter": max(300, min(6000, int(words_per_chapter))),
            "style_notes": style_notes.strip(),
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "story_bible": None,
            "outline": [],
            "summaries": {},
            "character_states": {},
            "chapters": {},
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "calls": 0,
            },
        }
        self.save(data)
        return data

    def save_chapter_text(self, chapter_num: int, title: str, content: str) -> Path:
        fp = self.chapters_dir / f"chapter_{chapter_num:03d}.txt"
        fp.write_text(f"{title}\n\n{content.strip()}\n", encoding="utf-8")
        return fp

    def build_continuity_context(self, data: Dict[str, Any], chapter_num: int) -> str:
        """Build compact rolling context: Story Bible + recent summaries + character states + previous ending."""
        parts: List[str] = []
        bible = data.get("story_bible") or {}
        if bible:
            parts.append(
                "【世界观与基调】\n"
                f"世界观：{bible.get('worldview', '')}\n"
                f"风格基调：{bible.get('tone', '')}\n"
                f"核心冲突：{bible.get('main_conflict', '')}"
            )
            chars = bible.get("characters") or []
            if chars:
                char_lines = []
                states = data.get("character_states") or {}
                for c in chars:
                    name = c.get("name", "")
                    cur_st = states.get(name, c.get("status", ""))
                    char_lines.append(
                        f"- {name}（{c.get('role', '')}）：{c.get('traits', '')}｜当前状态：{cur_st}"
                    )
                parts.append("【核心人物与最新状态】\n" + "\n".join(char_lines))

        summaries: Dict[str, str] = data.get("summaries") or {}
        prev_nums = sorted(int(k) for k in summaries.keys() if int(k) < chapter_num)
        if prev_nums:
            recent = prev_nums[-5:]
            sum_lines = [f"- 第{n}章摘要：{summaries[str(n)]}" for n in recent]
            parts.append("【前情提要】\n" + "\n".join(sum_lines))

        prev_ch = (data.get("chapters") or {}).get(str(chapter_num - 1))
        if prev_ch and prev_ch.get("content"):
            tail = prev_ch["content"].strip()[-600:]
            parts.append(f"【上一章结尾衔接】\n...{tail}")

        return "\n\n".join(parts)

    def export_merged(self, data: Dict[str, Any], fmt: str = "txt") -> Path:
        chapters = data.get("chapters") or {}
        ordered = sorted((int(k), v) for k, v in chapters.items())
        if fmt == "md":
            lines = [
                f"# {data['title']}\n",
                f"> 类型：{data['genre']} ｜ 关键词：{' / '.join(data.get('keywords', []))}\n",
            ]
            bible = data.get("story_bible") or {}
            if bible.get("worldview"):
                lines.append(f"## 设定简介\n\n{bible['worldview']}\n")
            for num, ch in ordered:
                lines.append(
                    f"## {ch.get('title', f'第{num}章')}\n\n{ch.get('content', '').strip()}\n"
                )
            out = self.project_dir / f"{data['title']}_完整版.md"
            out.write_text("\n".join(lines), encoding="utf-8")
            return out

        lines = [f"《{data['title']}》", f"类型：{data['genre']}", "=" * 40, ""]
        for num, ch in ordered:
            lines.append(ch.get("title", f"第{num}章"))
            lines.append("-" * 30)
            lines.append(ch.get("content", "").strip())
            lines.append("")
        out = self.project_dir / f"{data['title']}_完整版.txt"
        out.write_text("\n".join(lines), encoding="utf-8")
        return out


def list_projects(base_dir: Path) -> List[Dict[str, Any]]:
    if not base_dir.is_dir():
        return []
    result = []
    for sub in sorted(base_dir.iterdir(), reverse=True):
        meta = sub / "project.json"
        if meta.is_file():
            try:
                d = json.loads(meta.read_text(encoding="utf-8"))
                result.append(
                    {
                        "id": d.get("id", sub.name),
                        "title": d.get("title", sub.name),
                        "genre": d.get("genre", ""),
                        "num_chapters": d.get("num_chapters", 0),
                        "completed_chapters": len(d.get("chapters") or {}),
                        "updated_at": d.get("updated_at", ""),
                    }
                )
            except Exception:
                continue
    return result
