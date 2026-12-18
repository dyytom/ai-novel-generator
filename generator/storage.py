"""SQLite persistence for novel projects and generated chapters."""
from __future__ import annotations

import json
from contextlib import contextmanager
import os
import sqlite3
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = Path(os.getenv("NOVEL_DB_PATH", "data/novels.sqlite3"))
DEFAULT_SETTINGS = {
    "genre": "都市悬疑",
    "premise": "",
    "keywords": "",
    "world_setting": "",
    "characters": "",
    "outline": "",
    "story_memory": "",
}


def _connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def _db(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    connection = _connect(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db(db_path: str | Path | None = None) -> None:
    with _db(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                settings_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chapters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                chapter_number INTEGER NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(project_id, chapter_number)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_chapters_project ON chapters(project_id, chapter_number)")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS chapter_summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                chapter_number INTEGER NOT NULL,
                summary TEXT NOT NULL,
                character_states_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(project_id, chapter_number)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS character_relationships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                character_a TEXT NOT NULL,
                character_b TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                affinity_status TEXT NOT NULL DEFAULT '',
                faction_status TEXT NOT NULL DEFAULT '',
                last_changed_chapter INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(project_id, character_a, character_b)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS world_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                rule_text TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '硬设定',
                is_locked INTEGER NOT NULL DEFAULT 1,
                priority INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS foreshadowing (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                content TEXT NOT NULL,
                planted_chapter INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open', 'resolved')),
                resolved_chapter INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_memory_summaries ON chapter_summaries(project_id, chapter_number)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_memory_foreshadowing ON foreshadowing(project_id, status, planted_chapter)")



def list_projects(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with _db(db_path) as conn:
        rows = conn.execute(
            "SELECT id, title, created_at, updated_at FROM projects ORDER BY updated_at DESC, id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def create_project(title: str, db_path: str | Path | None = None) -> int:
    title = title.strip()
    if not title:
        raise ValueError("小说名称不能为空。")
    init_db(db_path)
    with _db(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO projects(title, settings_json) VALUES (?, ?)",
            (title, json.dumps(DEFAULT_SETTINGS, ensure_ascii=False)),
        )
        return int(cursor.lastrowid)


def get_project(project_id: int, db_path: str | Path | None = None) -> dict[str, Any] | None:
    init_db(db_path)
    with _db(db_path) as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        return None
    result = dict(row)
    try:
        settings = json.loads(result["settings_json"])
    except (TypeError, json.JSONDecodeError):
        settings = {}
    result["settings"] = {**DEFAULT_SETTINGS, **settings}
    return result


def update_project(
    project_id: int,
    title: str,
    settings: dict[str, Any],
    db_path: str | Path | None = None,
) -> None:
    title = title.strip()
    if not title:
        raise ValueError("小说名称不能为空。")
    init_db(db_path)
    with _db(db_path) as conn:
        cursor = conn.execute(
            """UPDATE projects SET title = ?, settings_json = ?,
               updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
            (title, json.dumps(settings, ensure_ascii=False), project_id),
        )
        if cursor.rowcount == 0:
            raise ValueError("找不到要更新的小说项目。")


def list_chapters(project_id: int, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with _db(db_path) as conn:
        rows = conn.execute(
            """SELECT chapter_number, content, created_at, updated_at
               FROM chapters WHERE project_id = ? ORDER BY chapter_number""",
            (project_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def save_project_chapter(
    project_id: int,
    chapter_number: int,
    content: str,
    db_path: str | Path | None = None,
) -> None:
    if chapter_number < 1:
        raise ValueError("章节编号必须大于 0。")
    if not content.strip():
        raise ValueError("章节内容不能为空。")
    init_db(db_path)
    with _db(db_path) as conn:
        conn.execute(
            """INSERT INTO chapters(project_id, chapter_number, content)
               VALUES (?, ?, ?)
               ON CONFLICT(project_id, chapter_number) DO UPDATE SET
                 content = excluded.content, updated_at = CURRENT_TIMESTAMP""",
            (project_id, chapter_number, content.strip()),
        )


def delete_project(project_id: int, db_path: str | Path | None = None) -> None:
    init_db(db_path)
    with _db(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))


def _list_memory_rows(table: str, project_id: int, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    allowed = {"chapter_summaries", "character_relationships", "world_rules", "foreshadowing"}
    if table not in allowed:
        raise ValueError("不支持的记忆数据表。")
    init_db(db_path)
    with _db(db_path) as conn:
        rows = conn.execute(f"SELECT * FROM {table} WHERE project_id = ? ORDER BY id", (project_id,)).fetchall()
    return [dict(row) for row in rows]


def list_character_relationships(project_id: int, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    return _list_memory_rows("character_relationships", project_id, db_path)


def upsert_character_relationship(
    project_id: int, character_a: str, character_b: str, relationship_type: str,
    affinity_status: str = "", faction_status: str = "", last_changed_chapter: int = 0,
    notes: str = "", db_path: str | Path | None = None,
) -> None:
    a, b = character_a.strip(), character_b.strip()
    if not a or not b or a == b or not relationship_type.strip():
        raise ValueError("关系双方必须是不同人物，且关系类型不能为空。")
    if last_changed_chapter < 0:
        raise ValueError("最近变更章节不能小于 0。")
    init_db(db_path)
    with _db(db_path) as conn:
        conn.execute("""
            INSERT INTO character_relationships
              (project_id, character_a, character_b, relationship_type, affinity_status,
               faction_status, last_changed_chapter, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id, character_a, character_b) DO UPDATE SET
              relationship_type=excluded.relationship_type,
              affinity_status=excluded.affinity_status,
              faction_status=excluded.faction_status,
              last_changed_chapter=excluded.last_changed_chapter,
              notes=excluded.notes, updated_at=CURRENT_TIMESTAMP
        """, (project_id, a, b, relationship_type.strip(), affinity_status, faction_status,
              last_changed_chapter, notes))


def delete_character_relationship(item_id: int, db_path: str | Path | None = None) -> None:
    with _db(db_path) as conn:
        conn.execute("DELETE FROM character_relationships WHERE id = ?", (item_id,))


def list_world_rules(project_id: int, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    return _list_memory_rows("world_rules", project_id, db_path)


def create_world_rule(project_id: int, rule_text: str, category: str = "硬设定",
                      is_locked: bool = True, priority: int = 0,
                      db_path: str | Path | None = None) -> int:
    if not rule_text.strip():
        raise ValueError("规则内容不能为空。")
    init_db(db_path)
    with _db(db_path) as conn:
        cur = conn.execute("""INSERT INTO world_rules(project_id, rule_text, category, is_locked, priority)
                              VALUES (?, ?, ?, ?, ?)""",
                           (project_id, rule_text.strip(), category.strip() or "硬设定", int(is_locked), priority))
        return int(cur.lastrowid)


def update_world_rule(item_id: int, rule_text: str, category: str, is_locked: bool,
                      priority: int, db_path: str | Path | None = None) -> None:
    if not rule_text.strip():
        raise ValueError("规则内容不能为空。")
    with _db(db_path) as conn:
        conn.execute("""UPDATE world_rules SET rule_text=?, category=?, is_locked=?, priority=?,
                        updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                     (rule_text.strip(), category, int(is_locked), priority, item_id))


def delete_world_rule(item_id: int, db_path: str | Path | None = None) -> None:
    with _db(db_path) as conn:
        conn.execute("DELETE FROM world_rules WHERE id = ?", (item_id,))


def list_foreshadowing(project_id: int, db_path: str | Path | None = None,
                       open_only: bool = False) -> list[dict[str, Any]]:
    rows = _list_memory_rows("foreshadowing", project_id, db_path)
    return [row for row in rows if not open_only or row["status"] == "open"]


def create_foreshadowing(project_id: int, content: str, planted_chapter: int,
                         db_path: str | Path | None = None) -> int:
    if not content.strip() or planted_chapter < 1:
        raise ValueError("伏笔内容不能为空，埋设章节必须大于 0。")
    init_db(db_path)
    with _db(db_path) as conn:
        cur = conn.execute("INSERT INTO foreshadowing(project_id, content, planted_chapter) VALUES (?, ?, ?)",
                           (project_id, content.strip(), planted_chapter))
        return int(cur.lastrowid)


def update_foreshadowing(item_id: int, content: str, status: str,
                         resolved_chapter: int | None,
                         db_path: str | Path | None = None) -> None:
    if not content.strip() or status not in {"open", "resolved"}:
        raise ValueError("伏笔内容或状态无效。")
    if status == "resolved" and (resolved_chapter is None or resolved_chapter < 1):
        raise ValueError("已回收伏笔必须填写回收章节。")
    if status == "open":
        resolved_chapter = None
    with _db(db_path) as conn:
        conn.execute("""UPDATE foreshadowing SET content=?, status=?, resolved_chapter=?,
                        updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                     (content.strip(), status, resolved_chapter, item_id))


def delete_foreshadowing(item_id: int, db_path: str | Path | None = None) -> None:
    with _db(db_path) as conn:
        conn.execute("DELETE FROM foreshadowing WHERE id = ?", (item_id,))


def save_chapter_summary(project_id: int, chapter_number: int, summary: str,
                         character_states: dict[str, Any] | None = None,
                         db_path: str | Path | None = None) -> None:
    if chapter_number < 1 or not summary.strip():
        raise ValueError("章节摘要不能为空，章节编号必须大于 0。")
    init_db(db_path)
    with _db(db_path) as conn:
        conn.execute("""INSERT INTO chapter_summaries(project_id, chapter_number, summary, character_states_json)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(project_id, chapter_number) DO UPDATE SET
                          summary=excluded.summary, character_states_json=excluded.character_states_json,
                          updated_at=CURRENT_TIMESTAMP""",
                     (project_id, chapter_number, summary.strip(),
                      json.dumps(character_states or {}, ensure_ascii=False)))


def list_chapter_summaries(project_id: int, db_path: str | Path | None = None,
                           limit: int = 5) -> list[dict[str, Any]]:
    init_db(db_path)
    with _db(db_path) as conn:
        rows = conn.execute("""SELECT chapter_number, summary, character_states_json
                               FROM chapter_summaries WHERE project_id=?
                               ORDER BY chapter_number DESC LIMIT ?""",
                            (project_id, max(1, limit))).fetchall()
    result = []
    for row in reversed(rows):
        item = dict(row)
        try:
            item["character_states"] = json.loads(item.pop("character_states_json"))
        except (TypeError, json.JSONDecodeError):
            item["character_states"] = {}
        result.append(item)
    return result
