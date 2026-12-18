"""Streamlit writing studio for AI Novel Generator."""
from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from generator.chapter_maker import merge_chapters, save_chapter
from generator.model_api import ModelAPIError, generate_text


st.set_page_config(page_title="AI Novel Studio", page_icon="📚", layout="wide")
st.title("📚 AI Novel Studio")
st.caption("从灵感、世界观到章节正文的 AI 小说创作工作台")

with st.sidebar:
    st.header("模型设置")
    st.caption("密钥优先读取 .env 中的 NOVEL_API_KEY。")
    api_key = st.text_input("API Key（仅本次会话）", type="password")
    base_url = st.text_input(
        "API Base URL",
        value=os.getenv("NOVEL_BASE_URL", "https://api.deepseek.com/v1"),
    )
    model = st.text_input("模型名称", value=os.getenv("NOVEL_MODEL", "deepseek-chat"))
    if st.button("应用本次会话设置", use_container_width=True):
        if api_key.strip():
            os.environ["NOVEL_API_KEY"] = api_key.strip()
        os.environ["NOVEL_BASE_URL"] = base_url.strip()
        os.environ["NOVEL_MODEL"] = model.strip()
        st.success("设置已应用到当前应用进程。")

if "chapters" not in st.session_state:
    st.session_state.chapters = []
if "outline" not in st.session_state:
    st.session_state.outline = ""

project_col, count_col = st.columns([3, 1])
with project_col:
    title = st.text_input("小说名称", value="未命名小说")
with count_col:
    chapter_count = st.number_input("本次生成章节数", min_value=1, max_value=20, value=3)

tab_idea, tab_world, tab_outline, tab_write = st.tabs(
    ["灵感设定", "世界观与人物", "故事大纲", "章节创作"]
)

with tab_idea:
    genre = st.text_input("小说题材", value="都市悬疑")
    premise = st.text_area("核心创意 / 一句话梗概", height=110, placeholder="例如：一名失忆的档案管理员发现，城市里每个人的记忆都被悄悄修改……")
    keywords = st.text_input("关键词", placeholder="悬疑、记忆、城市、身份谜题")

with tab_world:
    world_setting = st.text_area("世界观设定", height=180, placeholder="时代背景、地理环境、社会规则、特殊能力或科技设定……")
    characters = st.text_area("主要人物卡", height=220, placeholder="姓名：\n身份：\n性格：\n目标：\n秘密：\n人物关系：")

with tab_outline:
    st.write("先根据创意和设定生成故事大纲，再进入章节创作。")
    if st.button("✨ 生成故事大纲", type="primary"):
        prompt = f"""请为小说《{title}》设计一份可持续连载的详细故事大纲。
题材：{genre}
核心创意：{premise}
关键词：{keywords}
世界观：{world_setting}
主要人物：{characters}
请输出：故事卖点、核心冲突、主线悬念、人物成长弧、三幕式/阶段式剧情，以及章节级推进建议。设定要自洽，避免套路化。"""
        try:
            with st.spinner("正在构思故事大纲……"):
                st.session_state.outline = generate_text(
                    prompt,
                    system_prompt="你是资深类型小说策划编辑，擅长构建逻辑严密、具有商业可读性的长篇故事。",
                )
            st.success("大纲生成完成。")
        except ModelAPIError as exc:
            st.error(str(exc))
    st.text_area("大纲内容（可手动修改）", key="outline", height=420)

with tab_write:
    st.write("生成时会参考当前设定、大纲和上一章结尾，帮助保持故事连续。")
    if st.button("✍️ 开始生成章节", type="primary"):
        if not premise.strip() and not st.session_state.outline.strip():
            st.warning("请至少填写核心创意，或先生成故事大纲。")
        else:
            context = f"""小说：《{title}》
题材：{genre}
核心创意：{premise}
关键词：{keywords}
世界观：{world_setting}
人物设定：{characters}
故事大纲：{st.session_state.outline}
"""
            progress = st.progress(0)
            status = st.empty()
            generated_now = []
            start_index = len(st.session_state.chapters) + 1
            try:
                for offset in range(int(chapter_count)):
                    index = start_index + offset
                    previous = (
                        generated_now[-1][-1800:]
                        if generated_now
                        else (st.session_state.chapters[-1][-1800:] if st.session_state.chapters else "这是故事开端。")
                    )
                    prompt = f"""{context}
上一章结尾参考：
{previous}
请创作第{index}章。正文应有明确场景、人物行动、对话和情节推进，避免重复前文，并在结尾留下自然的阅读钩子。建议 1500-2500 中文字。"""
                    status.info(f"正在生成第 {index} 章……")
                    content = generate_text(
                        prompt,
                        system_prompt="你是一位专业中文长篇小说作家。严格遵守给定世界观和人物设定，保持情节连续。",
                    )
                    generated_now.append(content)
                    save_chapter(content, index)
                    progress.progress((offset + 1) / int(chapter_count))
                st.session_state.chapters.extend(generated_now)
                merge_chapters(len(st.session_state.chapters))
                status.success(f"本次完成 {len(generated_now)} 章，文件已保存到 novels/。")
            except ModelAPIError as exc:
                st.error(f"生成中断：{exc}。已完成章节已保存。")
    if st.session_state.chapters:
        st.subheader("已生成章节")
        for i, content in enumerate(st.session_state.chapters, start=1):
            with st.expander(f"第 {i} 章", expanded=(i == len(st.session_state.chapters))):
                st.markdown(content)
        combined = "\n\n---\n\n".join(st.session_state.chapters)
        st.download_button(
            "下载当前会话小说（TXT）",
            data=combined.encode("utf-8"),
            file_name=f"{title or 'novel'}.txt",
            mime="text/plain",
        )

st.divider()
st.caption("提示：当前版本使用会话内状态保存编辑过程，章节文件会写入 novels/。请定期下载备份；关闭或重启应用后，浏览器会话中的编辑状态不会自动恢复。")
