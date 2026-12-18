"""Utilities for saving and combining generated novel chapters."""
from __future__ import annotations

from pathlib import Path


def save_chapter(content: str, index: int, *, output_dir: str = "novels") -> Path:
    """Save one chapter as UTF-8 Markdown and return its path."""
    if index < 1:
        raise ValueError("章节编号必须大于 0。")
    if not content or not content.strip():
        raise ValueError("章节内容不能为空。")

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"chapter_{index:03d}.md"
    path.write_text(content.strip() + "\n", encoding="utf-8")
    return path


def merge_chapters(total: int, *, output_dir: str = "novels") -> list[Path]:
    """Create one complete TXT and numbered 10-chapter volumes."""
    if total < 1:
        raise ValueError("章节总数必须大于 0。")

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    existing: list[tuple[int, str]] = []
    for index in range(1, total + 1):
        path = directory / f"chapter_{index:03d}.md"
        if path.exists():
            existing.append((index, path.read_text(encoding="utf-8").strip()))

    if not existing:
        return []

    outputs: list[Path] = []
    full_text = "\n\n---\n\n".join(
        f"# 第{index}章\n\n{content}" for index, content in existing
    ) + "\n"
    full_path = directory / "novel_complete.txt"
    full_path.write_text(full_text, encoding="utf-8")
    outputs.append(full_path)

    for start in range(1, total + 1, 10):
        group = [(i, text) for i, text in existing if start <= i < start + 10]
        if not group:
            continue
        volume_text = "\n\n---\n\n".join(
            f"# 第{index}章\n\n{content}" for index, content in group
        ) + "\n"
        volume_path = directory / f"chapters_{start:03d}_{start + len(group) - 1:03d}.txt"
        volume_path.write_text(volume_text, encoding="utf-8")
        outputs.append(volume_path)

    return outputs
