"""Command-line entry point for AI Novel Generator."""
from __future__ import annotations

import os
import random

from generator.chapter_maker import merge_chapters, save_chapter
from generator.model_api import ModelAPIError, generate_chapter


def get_user_prompts() -> tuple[str, str]:
    print("—— AI Novel Generator ——")
    keywords = input("请输入 2-3 个关键词（空格分隔）：").strip()
    while not keywords:
        print("关键词不能为空。")
        keywords = input("请重新输入关键词：").strip()

    novel_type = input(
        "请选择小说类型（如现代都市、玄幻修仙、悬疑推理；留空为随机）："
    ).strip() or "随机"
    return keywords, novel_type


def main() -> int:
    keywords, novel_type = get_user_prompts()
    raw_count = input("生成章节数（默认 5，范围 1-100）：").strip()
    try:
        num_chapters = int(raw_count) if raw_count else 5
    except ValueError:
        print("章节数必须是整数。")
        return 2
    if not 1 <= num_chapters <= 100:
        print("章节数必须在 1 到 100 之间。")
        return 2

    output_dir = os.getenv("NOVEL_OUTPUT_DIR", "novels")
    os.makedirs(output_dir, exist_ok=True)
    chapters: list[str] = []
    print(f"准备生成 {num_chapters} 章。请稍候……")

    for idx in range(1, num_chapters + 1):
        chapter_title = f"第{idx}章"
        prompt = (
            f"小说关键词：{keywords}\n小说类型：{novel_type}\n"
            f"当前章节：{chapter_title}\n"
            "请延续前文情节，保持人物设定和故事逻辑一致。"
        )
        if chapters:
            prompt += "\n前一章结尾参考：\n" + chapters[-1][-1200:]

        try:
            content = generate_chapter(prompt, idx)
        except (ModelAPIError, ValueError) as exc:
            print(f"生成失败（{chapter_title}）：{exc}")
            print("已生成的章节会保留。请修正配置后重新运行。")
            return 1

        save_chapter(content, idx, output_dir=output_dir)
        chapters.append(content)
        print(f"已生成并保存：{chapter_title}")

    merge_chapters(num_chapters, output_dir=output_dir)
    print(f"全部完成！文件保存在：{output_dir}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
