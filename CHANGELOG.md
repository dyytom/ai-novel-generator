# Changelog

All notable changes to this project will be documented in this file.

## [1.0.0] - 2026-12-17

### Added
- **本地 Web 创作工作台 (`web_app.py` + `web/index.html`)**：零外部 Web 框架依赖，提供多项目管理、Story Bible 编辑、分章大纲、正文精修、滚动记忆视图、实时进度条与 TXT/Markdown 一键导出。
- **四阶段连贯写作引擎 (`generator/chapter_maker.py` & `memory_store.py`)**：实现 Story Bible → 分章大纲 → 正文撰写 → 滚动摘要与人物状态自动追踪，支持断点续写与单章导演指令重写。
- **统一 OpenAI 兼容多模型接入 (`generator/config.py` & `model_api.py`)**：内置 7 组服务商预设（离线演示模式、DeepSeek、硅基流动、通义千问、Gemini、OpenAI、本地 Ollama），增加自动重试、连通性测试与 Token 统计。
- **工程化与自动化测试**：新增 `tests/` 单元与实时 HTTP 集成测试、GitHub Actions CI、Issue 模板与 Windows 一键启动脚本。
- **旧版 CLI 兼容**：保留 generate_chapter、save_chapter、merge_chapters 与 save_and_merge_chapters 辅助接口，降低从 v0.1 升级时的调用迁移成本。
- **文档与安全说明**：修正 Python 最低版本标注及仓库内链接，补充本地 Web 服务的网络暴露风险和旧版散落章节文件迁移说明。
- **项目 ID 稳定性**：使用微秒级时间戳，降低同名项目在同一秒内创建时发生目录冲突的概率。

## [0.1.0] - 2026-05-26

### Added
- 初始命令行原型：基础章节生成与文本合并功能。
