"""Unit & integration tests for the 4-stage novel generation pipeline."""
from __future__ import annotations

from pathlib import Path

from generator.chapter_maker import (
    NovelPipeline,
    merge_chapters,
    save_and_merge_chapters,
    save_chapter,
)
from generator.config import LLMConfig, load_config, save_config
from generator.memory_store import (
    NovelProjectStore,
    extract_json_block,
    list_projects,
    slugify_project_id,
)
from generator.model_api import generate_chapter


def test_config_save_load_and_mask(tmp_path: Path, monkeypatch) -> None:
    for var in ("LLM_PROVIDER", "LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.delenv(var, raising=False)
    cfg = LLMConfig(
        provider="deepseek",
        api_key="sk-1234567890abcdef",
        base_url="https://api.deepseek.com/v1",
        model="deepseek-chat",
    )
    save_config(cfg, tmp_path)
    loaded = load_config(tmp_path)
    assert loaded.provider == "deepseek"
    assert loaded.api_key == "sk-1234567890abcdef"
    pub = loaded.to_public_dict()
    assert "api_key" not in pub
    assert pub["has_api_key"] is True
    assert pub["api_key_masked"] == "sk-1...cdef"


def test_extract_json_block_variants() -> None:
    assert extract_json_block('{"a": 1}') == {"a": 1}
    assert extract_json_block('好的，结果如下：\n```json\n[{"chapter": 1}]\n```') == [
        {"chapter": 1}
    ]
    assert extract_json_block('前置说明 {"ok": true} 尾部说明') == {"ok": True}


def test_full_pipeline_resume_and_export(tmp_path: Path) -> None:
    store = NovelProjectStore(tmp_path, "test_clocktower")
    store.create(
        title="雾海钟楼",
        genre="悬疑奇幻",
        keywords=["怀表", "时间回溯"],
        num_chapters=2,
        words_per_chapter=1200,
    )
    cfg = LLMConfig(provider="demo")
    pipeline = NovelPipeline(store, cfg)

    progress_log = []
    data = pipeline.run_full_pipeline(
        resume=True, progress_cb=lambda m, s, t: progress_log.append((m, s, t))
    )

    assert data["story_bible"] is not None
    assert len(data["outline"]) == 2
    assert len(data["chapters"]) == 2
    assert len(data["summaries"]) == 2
    assert "沈砚" in data["character_states"]
    assert data["usage"]["calls"] == 6  # bible + outline + 2*(chapter + summary)
    assert len(progress_log) >= 4

    # Verify continuity context for chapter 3 includes prior summaries & ending
    ctx = store.build_continuity_context(data, 3)
    assert "【世界观与基调】" in ctx
    assert "【前情提要】" in ctx
    assert "【上一章结尾衔接】" in ctx

    # Verify checkpoint resume makes 0 additional LLM calls
    calls_before = data["usage"]["calls"]
    data_resumed = pipeline.run_full_pipeline(resume=True)
    assert data_resumed["usage"]["calls"] == calls_before

    # Verify exports exist and are non-empty
    txt_out = store.export_merged(data, fmt="txt")
    md_out = store.export_merged(data, fmt="md")
    assert txt_out.is_file() and "雾海钟楼" in txt_out.read_text(encoding="utf-8")
    assert md_out.is_file() and "# 雾海钟楼" in md_out.read_text(encoding="utf-8")

    projects = list_projects(tmp_path)
    assert len(projects) == 1
    assert projects[0]["completed_chapters"] == 2


def test_backward_compatible_v01_helpers(tmp_path: Path) -> None:
    text = generate_chapter("测试第1章", index=1, config=LLMConfig(provider="demo"))
    assert len(text) > 50
    merged = save_and_merge_chapters([text], tmp_path, title="compat_test")
    assert merged.is_file()
    assert (tmp_path / "chapter_001.txt").is_file()

def test_v01_cli_helpers_remain_backward_compatible(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    first = save_chapter("旧版第一章", 1)
    second = save_chapter("旧版第二章", 2)
    assert first.name == "chapter_01.md"
    assert second.read_text(encoding="utf-8") == "旧版第二章"
    merge_chapters(2)
    merged = tmp_path / "novels" / "10_chapters.txt"
    assert merged.is_file()
    content = merged.read_text(encoding="utf-8")
    assert "旧版第一章" in content and "旧版第二章" in content


def test_project_ids_do_not_collide_for_same_title() -> None:
    first = slugify_project_id("同名小说")
    second = slugify_project_id("同名小说")
    assert first != second
