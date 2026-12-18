"""Offline tests for structured long-form novel memory."""
import json
import os
import tempfile
import unittest

from generator.storage import (
    create_project, create_foreshadowing, create_world_rule,
    list_character_relationships, list_foreshadowing, list_world_rules,
    save_chapter_summary, list_chapter_summaries, upsert_character_relationship,
)
from generator.story_memory import (
    build_next_chapter_context, extract_chapter_analysis, parse_chapter_analysis,
    persist_chapter_analysis,
)


class LongMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.temp.name, "memory.sqlite3")
        self.project_id = create_project("长篇记忆测试", self.db)

    def tearDown(self):
        self.temp.cleanup()

    def test_relationship_upsert_updates_existing_pair(self):
        upsert_character_relationship(self.project_id, "林岚", "顾川", "盟友",
                                      "信任上升", "调查组", 2, "共同调查", self.db)
        upsert_character_relationship(self.project_id, "林岚", "顾川", "互相怀疑",
                                      "信任下降", "调查组", 4, "发现隐瞒", self.db)
        rows = list_character_relationships(self.project_id, self.db)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["relationship_type"], "互相怀疑")
        self.assertEqual(rows[0]["last_changed_chapter"], 4)

    def test_foreshadowing_moves_from_open_to_resolved(self):
        clue_id = create_foreshadowing(self.project_id, "旧车票背面有神秘编号", 1, self.db)
        persist_chapter_analysis(self.project_id, 3, {
            "summary": "主角破解车票编号。",
            "character_states": [],
            "relationships": [],
            "foreshadowing_added": [],
            "foreshadowing_resolved": [{"content": "旧车票背面有神秘编号"}],
            "world_rules": [],
        }, self.db)
        clue = next(item for item in list_foreshadowing(self.project_id, self.db)
                    if item["id"] == clue_id)
        self.assertEqual(clue["status"], "resolved")
        self.assertEqual(clue["resolved_chapter"], 3)

    def test_context_contains_rules_relationships_open_clues_and_latest_five_summaries(self):
        create_world_rule(self.project_id, "雾中不能使用电子罗盘", "物理规则", True, 10, self.db)
        upsert_character_relationship(self.project_id, "林岚", "顾川", "搭档",
                                      "谨慎信任", "调查组", 5, "", self.db)
        create_foreshadowing(self.project_id, "钟楼每晚会响十三下", 2, self.db)
        for number in range(1, 8):
            save_chapter_summary(self.project_id, number, f"摘要内容{number}", {}, self.db)
        context = build_next_chapter_context(self.project_id, "上一章最终一句：门后有人。", self.db)
        self.assertIn("雾中不能使用电子罗盘", context)
        self.assertIn("林岚", context)
        self.assertIn("钟楼每晚会响十三下", context)
        self.assertIn("摘要内容7", context)
        self.assertIn("摘要内容3", context)
        self.assertNotIn("摘要内容2", context)
        self.assertIn("门后有人", context)

    def test_extraction_parser_accepts_fenced_json(self):
        payload = {"summary": "本章揭示关键线索。", "character_states": [],
                   "relationships": [], "foreshadowing_added": [],
                   "foreshadowing_resolved": [], "world_rules": []}
        parsed = parse_chapter_analysis("```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```")
        self.assertEqual(parsed["summary"], payload["summary"])

    def test_extraction_uses_offline_mock(self):
        payload = {"summary": "主角进入旧城。", "character_states": [],
                   "relationships": [], "foreshadowing_added": [],
                   "foreshadowing_resolved": [], "world_rules": []}
        def fake_generate(prompt, system_prompt=None):
            self.assertIn("第8章", prompt)
            return json.dumps(payload, ensure_ascii=False)
        self.assertEqual(extract_chapter_analysis(8, "正文", fake_generate)["summary"],
                         payload["summary"])


if __name__ == "__main__":
    unittest.main()
