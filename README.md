# AI Novel Generator · AI 长篇小说创作工坊

[![License: MIT](https://img.shields.io/github/license/dyytom/ai-novel-generator)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![CI](https://github.com/dyytom/ai-novel-generator/actions/workflows/ci.yml/badge.svg)](https://github.com/dyytom/ai-novel-generator/actions/workflows/ci.yml)

一款**开箱即用、零重型框架依赖**的本地 AI 长篇小说生成工具（支持 **Web 可视化工作台** 与 **CLI 命令行**）。通过 **Story Bible（世界观与人设圣经）→ 分章大纲 → 正文生成 → 滚动摘要与人物状态追踪** 四阶段流水线，解决长篇写作常见的“写到后面忘记前面设定、人物状态漂移、断网重来”等痛点。

> **English Summary:** A lightweight, zero-framework local AI long-form novel studio (Web UI + CLI) with a 4-stage continuity engine (Story Bible → Chapter Outline → Chapter Generation → Rolling Summary & Character State Tracking), supporting any OpenAI-compatible LLM (DeepSeek, SiliconFlow, Qwen, Gemini, OpenAI, local Ollama) plus an offline Demo Mode for instant testing.

- **多模型 API**：兼容 OpenAI Chat Completions 格式；默认配置 DeepSeek，可自定义 API 地址和模型名。
- **安全配置**：从本地 `.env` 或环境变量读取 API Key；不要提交真实密钥。
- **多项目管理**：创建并切换不同小说项目。
- **设定管理**：保存题材、核心创意、关键词、世界观、人物卡和故事大纲。
- **连续创作**：将上一章结尾与长篇记忆共同注入后续章节；生成中断时保留已完成章节。
- **结构化长篇记忆**：每章生成后自动提取章节摘要、人物状态、关系变化、世界规则和伏笔；结果写入 SQLite。
- **记忆库管理**：可视化管理人物关系、锁定世界规则与伏笔，支持增删改和伏笔 open / resolved 状态切换。
- **上下文自动拼装**：下一章自动注入锁定规则、人物状态与关系、未回收伏笔、最近 5 章摘要及上一章结尾。
- **兼容旧记忆**：原有可编辑的长篇记忆字段继续保留，作为补充背景。
- **本地持久化**：SQLite 保存项目设定与章节，重启后仍可继续编辑。
- **章节编辑与导出**：可编辑并保存章节，下载整本 TXT；同时在本地生成 Markdown 和分卷文件。
- **自动测试**：GitHub Actions 在 push / pull request 时运行单元测试。

## 核心特性

- **本地 Web 可视化工作台（免安装 Node/Flask）**：基于 Python 标准库启动，内置多项目管理、Story Bible 编辑、分章大纲、正文精修、实时进度条、模型连通性测试与一键导出。
- **四阶段连贯记忆引擎**：每生成一章正文，自动提炼剧情摘要并更新人物动态状态；撰写下一章时自动注入“世界观 + 最新人物状态 + 最近 5 章摘要 + 上一章结尾 600 字”，大幅降低人设崩塌。
- **断点续写 & 单章导演重写**：所有章节与设定持久化为本地 JSON 与独立 `.txt` 文件；中途中断可无缝续跑，也可对任意单章附加导演指令重新生成。
- **统一 OpenAI 兼容多模型接入**：内置 7 组服务商预设（**离线演示模式 / DeepSeek / 硅基流动 SiliconFlow / 通义千问 / Google Gemini / OpenAI / 本地 Ollama**），内置指数退避重试与 Token 消耗统计。
- **一键导出**：支持合并导出为整本 `.txt` 或带设定的 `.md` Markdown 文件。
- **SQLite 长篇记忆**：Streamlit 工作台可管理章节摘要、人物状态与关系、锁定世界规则和未回收伏笔，并自动将近期连续性信息加入下一章提示。

## 快速开始

### 1. 安装依赖

```bash
git clone https://github.com/dyytom/ai-novel-generator.git
cd ai-novel-generator
pip install -r requirements.txt
```

### 2. 启动本地 Web 工作台（推荐）

- **Windows 用户**：直接双击根目录的 **`启动网页版_Windows.bat`**，会自动检查依赖并打开浏览器。
- **命令行启动（Windows / macOS / Linux）**：

```bash
python web_app.py
# 或
python main.py --web
```

浏览器将自动打开 `http://127.0.0.1:8765`。默认启用 **离线演示模式（demo-mock-v1）**，无需 API Key 即可立刻新建项目并完整跑通四阶段流程；在右上角 **「模型配置」** 中切换为 DeepSeek / SiliconFlow / Ollama 等并点击 **「测试连通性」** 即可接入真实大模型。

### Streamlit 多项目工作台

另一个可选工作台使用 Streamlit 和 SQLite，支持多项目、结构化长篇记忆库及章节自动保存：

```bash
streamlit run app.py
```

默认数据库位于 `data/novels.sqlite3`。章节与导出文件保存在 `novels/`，请定期备份这两个本地数据目录。

### 4. 命令行模式（CLI）

```bash
# 离线演示模式快速体验（免 API Key）
python main.py --demo --title 雾海钟楼 --genre 悬疑奇幻 --keywords 怀表,时间回溯,钟楼 --chapters 3

# 交互式向导
python main.py

# 测试当前 API 连通性
python main.py --test-api
```

> 旧版数据说明：升级不会删除 novels/ 中已有的旧版章节文件；v1.0.0 的项目列表读取带有 project.json 的项目目录，因此旧版散落的章节文件不会自动显示为项目。请先自行备份旧版 novels/ 内容。

## 模型配置方式

本地 Web 工作台和 CLI 支持以下两种配置方式（环境变量优先级高于 `config.json`）：

1. **Web 工作台可视化配置**：点击右上角「模型配置」，自动保存到本地 `config.json`（已被 `.gitignore` 忽略，不会泄露密钥）。
2. **`.env` 环境变量**：复制 `.env.example` 为 `.env` 并填入：

```env
LLM_PROVIDER=deepseek
LLM_API_KEY=sk-your-key
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

Streamlit 工作台使用 `NOVEL_*` 环境变量；`.env.example` 同时列出两套配置：

```env
NOVEL_API_KEY=
NOVEL_BASE_URL=https://api.deepseek.com/v1
NOVEL_MODEL=deepseek-chat
NOVEL_TIMEOUT=120
NOVEL_OUTPUT_DIR=novels
# NOVEL_DB_PATH=data/novels.sqlite3
```

> 安全提示：Web 工作台默认只监听 127.0.0.1（仅本机访问）。服务没有用户登录或访问控制；不要在不可信网络中使用 --host 0.0.0.0 暴露服务，因为本机项目内容和模型配置接口可能被其他设备访问。真实 API Key 只保存在本地 config.json 或 .env，请勿提交到 Git。

## 项目结构

```text
ai-novel-generator/
├── generator/
│   ├── config.py          # 统一模型配置、7大服务商预设与 .env/config.json 加载
│   ├── model_api.py       # OpenAI 兼容客户端、指数退避重试、Token 统计与离线演示引擎
│   ├── memory_store.py    # 项目持久化、JSON 容错解析、滚动上下文拼接与 TXT/MD 导出
│   ├── chapter_maker.py   # 四阶段写作流水线（Story Bible -> Outline -> Chapter -> Summary）
│   ├── storage.py         # SQLite 项目、章节与结构化记忆持久化
│   └── story_memory.py    # 长篇记忆提取与下一章上下文拼装
├── app.py                 # Streamlit 多项目工作台
├── web/
│   └── index.html         # 零外部 CDN 依赖的现代单页创作工作台
├── web_app.py             # Python 标准库多线程 Web 服务器与 REST API
├── main.py                # CLI 命令行入口
├── 启动网页版_Windows.bat  # Windows 一键启动脚本
├── tests/                 # 自动化单元测试与真实 HTTP 接口集成测试
└── .github/workflows/     # GitHub Actions 自动化 CI
```

## 运行测试

```bash
pytest -v
python -m unittest discover -s tests -v
```

## 参与贡献

欢迎提交 Issue 或 Pull Request！详见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 开源协议

本项目基于 [MIT License](https://www.google.com/search?q=LICENSE) 开源。

## 安全

不要将真实 API Key、个人小说草稿或数据库备份提交到公开仓库。公开仓库只包含无密钥的 `.env.example`。

## 路线图

- [x] OpenAI 兼容模型调用和本地密钥配置
- [x] 命令行生成与章节导出
- [x] Streamlit 浏览器创作工作台
- [x] 多小说项目与 SQLite 本地持久化
- [x] 设定、大纲、章节编辑与 TXT 下载
- [x] 基础单元测试与 CI 工作流
- [x] 可编辑、持久化的长篇记忆与人物关系 / 伏笔追踪基础版
- [x] 结构化章节记忆提取、世界规则锁、上下文自动拼装与记忆库 CRUD
- [ ] 自动化设定一致性检查与分层记忆检索
- [ ] 流式生成、断点续写和任务队列
- [ ] 多用户协作、账号权限和云端部署
- [ ] 端到端测试、覆盖率报告和发布流程

## 贡献

欢迎提交 Issue 和 Pull Request。提交前请运行单元测试。

## License

MIT
