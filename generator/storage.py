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
