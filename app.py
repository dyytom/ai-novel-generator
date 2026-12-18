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
    list_character_relationships, upsert_character_relationship, delete_character_relationship,
    list_world_rules, create_world_rule, update_world_rule, delete_world_rule,
    list_foreshadowing, create_foreshadowing, update_foreshadowing, delete_foreshadowing,
)
from generator.story_memory import (build_story_memory_prompt, build_next_chapter_context,
                                    extract_chapter_analysis, persist_chapter_analysis)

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

tab_idea, tab_world, tab_outline, tab_memory, tab_memory_db, tab_write = st.tabs(["灵感设定", "世界观与人物", "故事大纲", "长篇记忆", "记忆库管理", "章节创作"])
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
        memory_prompt = build_story_memory_prompt(
            title=title,
            genre=genre,
            premise=premise,
            world_setting=world_setting,
            characters=characters,
            outline=outline,
            existing_memory=settings.get("story_memory", ""),
            chapters=chapters,
        )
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


with tab_memory_db:
    st.subheader("人物关系")
    st.caption("关系按项目隔离；相同人物组合再次保存时会更新现有关系。")
    with st.form(f"add_relationship_{project_id}"):
        c1, c2, c3 = st.columns(3)
        person_a = c1.text_input("人物 A")
        person_b = c2.text_input("人物 B")
        rel_type = c3.text_input("关系类型", placeholder="盟友 / 敌对 / 师徒")
        c4, c5, c6 = st.columns(3)
        affinity = c4.text_input("好感 / 态度")
        faction = c5.text_input("阵营状态")
        changed_chapter = c6.number_input("最近变更章节", min_value=0, value=0)
        rel_notes = st.text_input("关系变化说明")
        if st.form_submit_button("新增 / 更新关系"):
            try:
                upsert_character_relationship(int(project_id), person_a, person_b, rel_type,
                                              affinity, faction, int(changed_chapter), rel_notes)
                st.success("人物关系已保存。")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    for rel in list_character_relationships(int(project_id)):
        with st.expander(f"{rel['character_a']} ↔ {rel['character_b']} · {rel['relationship_type']}"):
            with st.form(f"edit_rel_{rel['id']}"):
                a = st.text_input("人物 A", rel["character_a"])
                b = st.text_input("人物 B", rel["character_b"])
                typ = st.text_input("关系类型", rel["relationship_type"])
                aff = st.text_input("好感 / 态度", rel["affinity_status"])
                fac = st.text_input("阵营状态", rel["faction_status"])
                ch = st.number_input("最近变更章节", min_value=0, value=int(rel["last_changed_chapter"]))
                notes = st.text_input("说明", rel["notes"])
                x, y = st.columns(2)
                save = x.form_submit_button("保存修改")
                remove = y.form_submit_button("删除关系")
                if save:
                    try:
                        delete_character_relationship(rel["id"])
                        upsert_character_relationship(int(project_id), a, b, typ, aff, fac, int(ch), notes)
                        st.success("关系已更新。")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
                if remove:
                    delete_character_relationship(rel["id"])
                    st.rerun()

    st.divider()
    st.subheader("世界观硬规则")
    with st.form(f"add_rule_{project_id}"):
        rule_text = st.text_area("规则内容")
        rule_category = st.text_input("规则分类", value="硬设定")
        rule_locked = st.checkbox("锁定规则（生成章节时强制注入）", value=True)
        rule_priority = st.number_input("优先级", min_value=0, max_value=100, value=0)
        if st.form_submit_button("添加规则"):
            try:
                create_world_rule(int(project_id), rule_text, rule_category, rule_locked, int(rule_priority))
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    for rule in list_world_rules(int(project_id)):
        with st.expander(f"[{'锁定' if rule['is_locked'] else '普通'}] {rule['rule_text'][:70]}"):
            with st.form(f"edit_rule_{rule['id']}"):
                rt = st.text_area("规则内容", rule["rule_text"])
                rc = st.text_input("分类", rule["category"])
                rl = st.checkbox("锁定规则", value=bool(rule["is_locked"]))
                rp = st.number_input("优先级", min_value=0, max_value=100, value=int(rule["priority"]))
                x, y = st.columns(2)
                if x.form_submit_button("保存规则"):
                    update_world_rule(rule["id"], rt, rc, rl, int(rp))
                    st.rerun()
                if y.form_submit_button("删除规则"):
                    delete_world_rule(rule["id"])
                    st.rerun()

    st.divider()
    st.subheader("伏笔追踪")
    with st.form(f"add_clue_{project_id}"):
        clue_content = st.text_area("伏笔内容")
        planted = st.number_input("埋设章节", min_value=1, value=max(1, len(chapters)))
        if st.form_submit_button("新增伏笔"):
            try:
                create_foreshadowing(int(project_id), clue_content, int(planted))
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    for clue in list_foreshadowing(int(project_id)):
        state_label = "待回收" if clue["status"] == "open" else f"已回收（第{clue['resolved_chapter']}章）"
        with st.expander(f"{state_label} · {clue['content'][:70]}"):
            with st.form(f"edit_clue_{clue['id']}"):
                cc = st.text_area("伏笔内容", clue["content"])
                cs = st.selectbox("状态", ["open", "resolved"],
                                  index=0 if clue["status"] == "open" else 1)
                resolved_num = st.number_input("回收章节（open 状态可留 0）", min_value=0,
                                               value=int(clue["resolved_chapter"] or 0))
                x, y = st.columns(2)
                if x.form_submit_button("保存伏笔"):
                    try:
                        update_foreshadowing(clue["id"], cc, cs,
                                             int(resolved_num) if cs == "resolved" else None)
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
                if y.form_submit_button("删除伏笔"):
                    delete_foreshadowing(clue["id"])
                    st.rerun()

\ncurrent_settings = {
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
结构化长篇记忆（世界规则、人物关系、未回收伏笔、最近五章摘要）：
{build_next_chapter_context(int(project_id), last_content)}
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
                    try:
                        analysis = extract_chapter_analysis(chapter_number, content, generate_text)
                        persist_chapter_analysis(int(project_id), chapter_number, analysis)
                    except Exception as memory_error:
                        status.warning(f"第 {chapter_number} 章正文已保存，但自动记忆提取失败，可稍后重试：{memory_error}")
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
