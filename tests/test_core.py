"""Unit tests for core generation, chapter exports and SQLite persistence."""
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from generator.chapter_maker import merge_chapters, save_chapter
from generator.model_api import ModelAPIError, _get_config, generate_text
from generator.storage import (
    create_project, delete_project, get_project, list_chapters, save_project_chapter, update_project,
    upsert_character_relationship, list_character_relationships, add_foreshadowing,
    list_foreshadowing, update_foreshadowing, save_world_rule, list_world_rules,
    save_chapter_summary, list_chapter_summaries,
)
from generator.story_memory import build_story_memory_prompt
from generator.long_memory import build_next_chapter_context, parse_extraction, persist_chapter_analysis


class ChapterMakerTests(unittest.TestCase):
    def test_save_and_merge_chapters(self):
        with tempfile.TemporaryDirectory() as directory:
            save_chapter("第一章内容", 1, output_dir=directory)
            save_chapter("第二章内容", 2, output_dir=directory)
            outputs = merge_chapters(2, output_dir=directory)
            self.assertEqual(len(outputs), 2)
            with open(os.path.join(directory, "novel_complete.txt"), encoding="utf-8") as file:
                content = file.read()
            self.assertIn("第一章内容", content)
            self.assertIn("第二章内容", content)

    def test_reject_empty_chapter(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                save_chapter("  ", 1, output_dir=directory)


class StoryMemoryTests(unittest.TestCase):
    def test_memory_prompt_keeps_latest_twelve_chapters_and_existing_memory(self):
        chapters = [
            {"chapter_number": number, "content": f"第{number}章的剧情"}
            for number in range(1, 15)
        ]
        prompt = build_story_memory_prompt(
            title="雾城档案",
            genre="悬疑",
            premise="寻找失踪者",
            world_setting="雾城",
            characters="林岚：调查员",
            outline="揭开真相",
            existing_memory="林岚已找到旧车票。",
            chapters=chapters,
        )
        self.assertIn("林岚已找到旧车票。", prompt)
        self.assertIn("第14章的剧情", prompt)
        self.assertIn("第3章的剧情", prompt)
        self.assertNotIn("第2章的剧情", prompt)

    def test_long_chapter_excerpt_preserves_opening_and_ending(self):
        content = "开头线索。" + ("中间内容。" * 1500) + "结尾发现关键证据。"
        prompt = build_story_memory_prompt(
            title="测试", genre="", premise="", world_setting="", characters="",
            outline="", existing_memory="", chapters=[{"chapter_number": 1, "content": content}],
        )
        self.assertIn("开头线索。", prompt)
        self.assertIn("结尾发现关键证据。", prompt)
        self.assertIn("中间内容省略", prompt)


class StorageTests(unittest.TestCase):
    def test_project_settings_and_chapters_persist(self):
        with tempfile.TemporaryDirectory() as directory:
            db = os.path.join(directory, "test.sqlite3")
            project_id = create_project("测试小说", db)
            project = get_project(project_id, db)
            self.assertEqual(project["settings"]["genre"], "都市悬疑")
            settings = {**project["settings"], "premise": "一段测试故事"}
            update_project(project_id, "测试小说", settings, db)
            save_project_chapter(project_id, 1, "第一章正文", db)
            chapters = list_chapters(project_id, db)
            self.assertEqual(chapters[0]["content"], "第一章正文")
            self.assertEqual(get_project(project_id, db)["settings"]["premise"], "一段测试故事")

    def test_story_memory_persists_and_defaults_for_existing_projects(self):
        with tempfile.TemporaryDirectory() as directory:
            db = os.path.join(directory, "test.sqlite3")
            project_id = create_project("记忆测试", db)
            project = get_project(project_id, db)
            self.assertEqual(project["settings"]["story_memory"], "")
            settings = {**project["settings"], "story_memory": "主角已发现第一条线索。"}
            update_project(project_id, "记忆测试", settings, db)
            self.assertEqual(
                get_project(project_id, db)["settings"]["story_memory"],
                "主角已发现第一条线索。",
            )

    def test_reject_invalid_project_and_chapter(self):
        with tempfile.TemporaryDirectory() as directory:
            db = os.path.join(directory, "test.sqlite3")
            with self.assertRaises(ValueError):
                create_project("  ", db)
            project_id = create_project("测试", db)
            with self.assertRaises(ValueError):
                save_project_chapter(project_id, 0, "正文", db)

    def test_saving_same_chapter_updates_existing_content(self):
        with tempfile.TemporaryDirectory() as directory:
            db = os.path.join(directory, "test.sqlite3")
            project_id = create_project("测试小说", db)
            save_project_chapter(project_id, 1, "初稿", db)
            save_project_chapter(project_id, 1, "修订稿", db)
            chapters = list_chapters(project_id, db)
            self.assertEqual(len(chapters), 1)
            self.assertEqual(chapters[0]["content"], "修订稿")

    def test_deleting_project_also_deletes_its_chapters(self):
        with tempfile.TemporaryDirectory() as directory:
            db = os.path.join(directory, "test.sqlite3")
            project_id = create_project("待删除小说", db)
            save_project_chapter(project_id, 1, "章节正文", db)
            delete_project(project_id, db)
            self.assertIsNone(get_project(project_id, db))
            self.assertEqual(list_chapters(project_id, db), [])


class ModelApiTests(unittest.TestCase):
    def test_requires_api_key(self):
        with patch.dict(os.environ, {"NOVEL_API_KEY": ""}, clear=False):
            with self.assertRaises(ModelAPIError):
                _get_config()

    @patch("generator.model_api.requests.post")
    @patch.dict(os.environ, {
        "NOVEL_API_KEY": "test-key",
        "NOVEL_BASE_URL": "https://example.test/v1",
        "NOVEL_MODEL": "test-model",
    })
    def test_generate_text_uses_chat_completions(self, post):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "  测试生成内容  "}}]}
        response.raise_for_status.return_value = None
        post.return_value = response
        self.assertEqual(generate_text("写一段故事", system_prompt="你是作家"), "测试生成内容")
        self.assertEqual(post.call_args.args[0], "https://example.test/v1/chat/completions")
        self.assertEqual(post.call_args.kwargs["json"]["model"], "test-model")


if __name__ == "__main__":
    unittest.main()
