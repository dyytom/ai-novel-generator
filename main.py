"""Command-line entry point for AI Novel Generator v1.0.0."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from generator import __version__
from generator.chapter_maker import NovelPipeline
from generator.config import LLMConfig, load_config
from generator.memory_store import NovelProjectStore, slugify_project_id
from generator.model_api import LLMClient


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-novel-generator",
        description="AI 长篇小说生成器：支持 Story Bible 设定、分章大纲、滚动记忆连贯续写与本地 Web 工作台。",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--web", action="store_true", help="启动本地 Web UI 创作工作台")
    parser.add_argument("--port", type=int, default=8765, help="Web 工作台端口（默认 8765）")
    parser.add_argument("--demo", action="store_true", help="使用内置离线演示模式（免 API Key）")
    parser.add_argument("--test-api", action="store_true", help="仅测试当前 LLM API 连通性")
    parser.add_argument("--title", type=str, help="小说书名")
    parser.add_argument("--genre", type=str, default="悬疑奇幻", help="小说类型")
    parser.add_argument("--keywords", type=str, default="", help="核心关键词（逗号分隔）")
    parser.add_argument("--chapters", type=int, default=3, help="计划章节数（默认 3）")
    parser.add_argument("--words", type=int, default=1500, help="单章目标字数（默认 1500）")
    parser.add_argument("--style", type=str, default="", help="文风与节奏要求")
    parser.add_argument("--output-dir", type=str, default="novels", help="输出目录（默认 novels）")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    project_root = Path(__file__).resolve().parent

    if args.web:
        from web_app import run_web_server

        run_web_server(port=args.port, open_browser=True, project_root=project_root)
        return 0

    cfg: LLMConfig = load_config(project_root)
    if args.demo:
        cfg.provider = "demo"
        cfg.model = "demo-mock-v1"

    if args.test_api:
        ok, msg = LLMClient(cfg).test_connection()
        print(f"[{'OK' if ok else 'FAIL'}] {msg}")
        return 0 if ok else 1

    title = args.title
    genre = args.genre
    keywords_raw = args.keywords
    num_chapters = args.chapters
    words = args.words
    style = args.style

    if not title:
        print(f"=== AI Novel Generator v{__version__} ({cfg.provider} / {cfg.model}) ===")
        print("提示：也可运行 `python main.py --web` 打开可视化网页工作台。\n")
        title = input("请输入小说书名（默认：雾海钟楼）：").strip() or "雾海钟楼"
        genre = input(f"请输入小说类型（默认：{genre}）：").strip() or genre
        keywords_raw = (
            input("请输入核心关键词，逗号分隔（默认：怀表,时间回溯,钟楼）：").strip()
            or "怀表,时间回溯,钟楼"
        )
        ch_in = input(f"请输入计划章节数（默认：{num_chapters}）：").strip()
        if ch_in.isdigit():
            num_chapters = int(ch_in)

    keywords = [
        k.strip() for k in keywords_raw.replace("，", ",").split(",") if k.strip()
    ]
    base_dir = Path(args.output_dir)
    if not base_dir.is_absolute():
        base_dir = project_root / base_dir

    pid = slugify_project_id(title)
    store = NovelProjectStore(base_dir, pid)
    store.create(
        title=title,
        genre=genre,
        keywords=keywords,
        num_chapters=num_chapters,
        words_per_chapter=words,
        style_notes=style,
    )

    pipeline = NovelPipeline(store, cfg)

    def _progress(msg: str, step: int, total: int) -> None:
        print(f"[{step}/{total}] {msg}")

    data = pipeline.run_full_pipeline(resume=True, progress_cb=_progress)
    txt_file = store.project_dir / f"{data['title']}_完整版.txt"
    md_file = store.project_dir / f"{data['title']}_完整版.md"
    usage = data.get("usage", {})
    print("\n生成完成！")
    print(f"项目目录：{store.project_dir}")
    print(f"TXT 完整版：{txt_file}")
    print(f"Markdown 完整版：{md_file}")
    print(
        f"调用统计：{usage.get('calls', 0)} 次请求，共 {usage.get('total_tokens', 0)} tokens"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
