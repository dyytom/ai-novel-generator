"""Streamlit multi-project writing studio with SQLite persistence."""
from __future__ import annotations

import os

import streamlit as st

from generator.chapter_maker import merge_chapters, save_chapter
from generator.model_api import ModelAPIError, generate_text
from generator.storage import (
    create_project,
    get_project,
    list_chapters,
    list_projects,
    save_project_chapter,
    update_project,
)

st.set_page_config(page_title="AI Novel Studio", page_icon="📚", layout="wide")
st.title("📚 AI Novel Studio")
st.caption("多项目管理 · 世界观与人物设定 · AI 大纲 · 连续章节创作 · SQLite 自动保存")

with st.sidebar:
    st.header("模型设置")
    st.caption("可使用项目根目录 .env 中的 NOVEL_API_KEY，也可在此临时填写。")
    api_key = st.text_input("API Key（仅当前应用进程）", type="password")
    base_url = st.text_input("API Base URL", value=os.getenv("NOVEL_BASE_URL", "https://api.deepseek.com/v1"))
    model = st.text_input("模型名称", value=os.getenv("NOVEL_MODEL", "deepseek-chat"))
    if st.button("应用模型设置", use_container_width=True):
        if api_key.strip():
            os.environ["NOVEL_API_KEY"] = api_key.strip()
        os.environ["NOVEL_BASE_URL"] = base_url.strip()
        os.environ["NOVEL_MODEL"] = model.strip()
        st.success("模型设置已应用。")

st.subheader("小说项目")
projects = list_projects()
project_options = {f'{p["title"]}（#{p["id"]}）': p["id"] for p in projects}
if projects:
    labels = list(project_options)
    current_id = st.session_state.get("active_project_id", projects[0]["id"])
    current_label = next((label for label, pid in project_options.items() if pid == current_id), labels[0])
    selected_label = st.selectbox("选择已有项目", labels, index=labels.index(current_label))
    st.session_state.active_project_id = project_options[selected_label]
else:
    st.info("还没有小说项目。先创建一个新项目。")

with st.form("new_project_form", clear_on_submit=True):
    new_title = st.text_input("新小说名称", placeholder="例如：雾城档案")
    create_clicked = st.form_submit_button("＋ 创建新项目")
if create_clicked:
    try:
        st.session_state.active_project_id = create_project(new_title)
        st.success("项目已创建。")
        st.rerun()
    except ValueError as exc:
        st.error(str(exc))

project_id = st.session_state.get("active_project_id")
if not project_id:
    st.stop()

project = get_project(int(project_id))
if not project:
    st.error("项目不存在，请重新选择或创建。")
    st.stop()

settings = project["settings"]
chapters = list_chapters(int(project_id))
st.caption(f'当前项目：{project["title"]} · 已保存 {len(chapters)} 章')

title = st.text_input("小说名称", value=project["title"], key=f"title_{project_id}")
count = st.number_input("本次生成章节数", min_value=1, max_value=20, value=3, key=f"count_{project_id}")

tab_idea, tab_world, tab_outline, tab_memory, tab_write = st.tabs(["灵感设定", "世界观与人物", "故事大纲", "长篇记忆", "章节创作"])
with tab_idea:
    genre = st.text_input("小说题材", value=settings["genre"], key=f"genre_{project_id}")
    premise = st.text_area("核心创意 / 一句话梗概", value=settings["premise"], height=110, key=f"premise_{project_id}")
    keywords = st.text_input("关键词", value=settings["keywords"], key=f"keywords_{project_id}")
with tab_world:
    world_setting = st.text_area("世界观设定", value=settings["world_setting"], height=180, key=f"world_{project_id}")
    characters = st.text_area("主要人物卡", value=settings["characters"], height=220, key=f"characters_{project_id}")
with tab_outline:
    if st.button("✨ AI 生成故事大纲", type="primary"):
        prompt = f"""为《{title}》设计可持续连载的详细故事大纲。
题材：{genre}
核心创意：{premise}
关键词：{keywords}
世界观：{world_setting}
主要人物：{characters}
输出故事卖点、核心冲突、主线悬念、人物成长弧、阶段式剧情和章节推进建议。确保设定自洽。"""
        try:
            with st.spinner("正在构思故事大纲……"):
                generated_outline = generate_text(
                    prompt,
                    system_prompt="你是资深类型小说策划编辑，擅长构建逻辑严密、具有商业可读性的长篇故事。",
                )
            st.session_state[f"outline_{project_id}"] = generated_outline
            update_project(int(project_id), title, {
                "genre": genre, "premise": premise, "keywords": keywords,
                "world_setting": world_setting, "characters": characters,
                "outline": generated_outline, "story_memory": settings.get("story_memory", ""),
            })
            st.success("大纲已生成并保存。")
        except ModelAPIError as exc:
            st.error(str(exc))
    outline = st.text_area("故事大纲（可手动编辑）", value=settings["outline"], height=350, key=f"outline_{project_id}")

with tab_memory:
    st.write("长篇记忆用于跨章节追踪剧情摘要、人物状态与关系、不可违反的世界规则，以及尚未回收的伏笔。内容会随项目保存，也可以手动修改。")
    memory_key = f"story_memory_{project_id}"
    if st.button("🧠 根据已写章节整理 / 更新记忆", disabled=not chapters):
        source_chapters = "\\n\\n".join(
            f"第{item['chapter_number']}章：\\n{item['content'][:5000]}"
            for item in chapters[-12:]
        )
        memory_prompt = f"""请为长篇小说《{title}》更新一份可供后续章节使用的连续性记忆。
题材：{genre}
核心创意：{premise}
世界观：{world_setting}
人物设定：{characters}
故事大纲：{outline}
已有记忆（如有，请在保留仍有效信息的基础上更新）：
{settings.get("story_memory", "")}
最近章节正文（最多提供最近12章）：
{source_chapters}

请用中文按以下标题输出，明确区分已发生事实与推测，不要擅自添加原文没有的事实：
## 当前剧情摘要
## 人物状态与关系变化
## 已确认的世界规则与重要设定
## 尚未解决的冲突与伏笔
## 下一阶段需要保持的连续性
内容务必具体、简洁、可直接用于后续章节创作。"""
        try:
            with st.spinner("正在梳理人物、剧情和伏笔……"):
                updated_memory = generate_text(
                    memory_prompt,
                    system_prompt="你是严谨的长篇小说连续性编辑。只根据提供的设定和正文提取信息，不能臆造情节。",
                )
            st.session_state[memory_key] = updated_memory
            st.success("长篇记忆已更新。请检查下方内容，项目会自动保存。")
        except ModelAPIError as exc:
            st.error(str(exc))
    story_memory = st.text_area(
        "故事记忆（可编辑）",
        value=settings.get("story_memory", ""),
        height=360,
        key=memory_key,
        placeholder="尚未建立记忆。生成若干章节后，点击上方按钮整理；也可以直接填写。",
    )

current_settings = {
    "genre": genre,
    "premise": premise,
    "keywords": keywords,
    "world_setting": world_setting,
    "characters": characters,
    "outline": outline,
    "story_memory": story_memory,
}
try:
    update_project(int(project_id), title, current_settings)
except ValueError as exc:
    st.error(str(exc))

with tab_write:
    st.write("章节和项目设定会保存到本地 SQLite 数据库；重新打开应用后仍可继续。")
    if st.button("✍️ 开始生成章节", type="primary"):
        if not premise.strip() and not outline.strip():
            st.warning("请至少填写核心创意，或先生成故事大纲。")
        else:
            context = f"""小说：《{title}》
题材：{genre}
核心创意：{premise}
关键词：{keywords}
世界观：{world_setting}
人物设定：{characters}
故事大纲：{outline}
长篇连续性记忆（优先遵守；如与最新章节冲突，以已写正文为准）：
{story_memory}
"""
            progress = st.progress(0)
            status = st.empty()
            existing = list_chapters(int(project_id))
            last_content = existing[-1]["content"] if existing else ""
            start_number = (existing[-1]["chapter_number"] + 1) if existing else 1
            completed = 0
            for offset in range(int(count)):
                chapter_number = start_number + offset
                prompt = f"""{context}
上一章结尾参考：
{last_content[-2200:] if last_content else "这是故事开端。"}
长篇记忆：
{story_memory}
请创作第{chapter_number}章。正文要有具体场景、人物行动、对话和情节推进，避免重复，并在结尾留下自然的阅读钩子。"""
                try:
                    status.info(f"正在生成第 {chapter_number} 章……")
                    content = generate_text(
                        prompt,
                        system_prompt="你是一位专业中文长篇小说作家。严格遵守给定世界观和人物设定，保持情节连续。",
                    )
                    save_project_chapter(int(project_id), chapter_number, content)
                    save_chapter(content, chapter_number, output_dir=f"novels/project_{project_id}")
                    last_content = content
                    completed += 1
                    progress.progress(completed / int(count))
                except ModelAPIError as exc:
                    status.error(f"生成中断：{exc}。此前完成的章节已保存。")
                    break
            if completed:
                merge_chapters(start_number + completed - 1, output_dir=f"novels/project_{project_id}")
                status.success(f"本次完成 {completed} 章，已自动保存到数据库和 novels/project_{project_id}/。")
                st.rerun()

chapters = list_chapters(int(project_id))
if chapters:
    st.subheader("章节目录")
    for chapter in chapters:
        number = chapter["chapter_number"]
        with st.expander(f'第 {number} 章', expanded=(number == chapters[-1]["chapter_number"])):
            edited = st.text_area("正文", value=chapter["content"], height=260, key=f"chapter_{project_id}_{number}")
            if st.button("保存本章修改", key=f"save_{project_id}_{number}"):
                save_project_chapter(int(project_id), number, edited)
                save_chapter(edited, number, output_dir=f"novels/project_{project_id}")
                merge_chapters(chapters[-1]["chapter_number"], output_dir=f"novels/project_{project_id}")
                st.success("章节修改已保存。")
                st.rerun()
    full_text = "\n\n---\n\n".join(
        f"# 第{item['chapter_number']}章\n\n{item['content']}" for item in chapters
    )
    st.download_button("下载整本小说（TXT）", full_text.encode("utf-8"), file_name=f"{title or 'novel'}.txt", mime="text/plain")

st.divider()
st.caption("数据库默认位于 data/novels.sqlite3。请定期备份 data/ 和 novels/ 目录；本地数据库不会自动同步到云端。")
