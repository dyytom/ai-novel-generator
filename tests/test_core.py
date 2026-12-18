"""Unit tests for chapter file management and model API configuration."""
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from generator.chapter_maker import merge_chapters, save_chapter
from generator.model_api import ModelAPIError, _get_config, generate_text


class ChapterMakerTests(unittest.TestCase):
    def test_save_and_merge_chapters(self):
        with tempfile.TemporaryDirectory() as directory:
            save_chapter("第一章内容", 1, output_dir=directory)
            save_chapter("第二章内容", 2, output_dir=directory)
            outputs = merge_chapters(2, output_dir=directory)

            self.assertEqual(len(outputs), 2)
            complete = os.path.join(directory, "novel_complete.txt")
            with open(complete, encoding="utf-8") as file:
                content = file.read()
            self.assertIn("第一章内容", content)
            self.assertIn("第二章内容", content)

    def test_reject_empty_chapter(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                save_chapter("  ", 1, output_dir=directory)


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
        response.json.return_value = {
            "choices": [{"message": {"content": "  测试生成内容  "}}]
        }
        response.raise_for_status.return_value = None
        post.return_value = response

        result = generate_text("写一段故事", system_prompt="你是作家")

        self.assertEqual(result, "测试生成内容")
        self.assertEqual(
            post.call_args.args[0],
            "https://example.test/v1/chat/completions",
        )
        self.assertEqual(post.call_args.kwargs["json"]["model"], "test-model")


if __name__ == "__main__":
    unittest.main()
