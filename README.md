# AI Novel Generator | AI 小说创作平台

面向中文长篇小说创作的开源 AI 工作台，支持 OpenAI 兼容模型、多个小说项目、世界观与人物设定、故事大纲、章节生成、SQLite 本地持久化和 TXT 导出。

## 功能

- **多模型 API**：兼容 OpenAI Chat Completions 格式；默认配置 DeepSeek，可自定义 API 地址和模型名。
- **安全配置**：从本地 `.env` 或环境变量读取 API Key；不要提交真实密钥。
- **多项目管理**：创建并切换不同小说项目。
- **设定管理**：保存题材、核心创意、关键词、世界观、人物卡和故事大纲。
- **连续创作**：将上一章结尾与长篇记忆共同注入后续章节；生成中断时保留已完成章节。
- **结构化长篇记忆**：每章生成后自动提取摘要、人物状态、人物关系变化和伏笔埋设 / 回收，结构化写入 SQLite；提取失败不影响章节正文保存。\n- **连续性上下文**：下一章自动注入锁定世界规则、人物关系、未回收伏笔、最近 5 章摘要和上一章结尾。\n- **记忆管理面板**：可视化增删改人物关系、世界规则和伏笔状态，支持标记伏笔回收章节。
- **本地持久化**：SQLite 保存项目设定与章节，重启后仍可继续编辑。
- **章节编辑与导出**：可编辑并保存章节，下载整本 TXT；同时在本地生成 Markdown 和分卷文件。
- **自动测试**：GitHub Actions 在 push / pull request 时运行单元测试。

## 环境要求

- Python 3.10+
- 一个 OpenAI 兼容模型服务的 API Key

## 安装

```bash
git clone https://github.com/dyytom/ai-novel-generator.git
cd ai-novel-generator
python -m venv .venv
```

激活虚拟环境：

- Windows PowerShell：`.venv\\Scripts\\Activate.ps1`
- macOS / Linux：`source .venv/bin/activate`

安装依赖：

```bash
pip install -r requirements.txt
```

复制 `.env.example` 为 `.env`，填写模型服务商配置：

```dotenv
NOVEL_API_KEY=你的_API_Key
NOVEL_BASE_URL=https://api.deepseek.com/v1
NOVEL_MODEL=deepseek-chat
NOVEL_TIMEOUT=120
NOVEL_OUTPUT_DIR=novels
# 可选：自定义 SQLite 路径
# NOVEL_DB_PATH=data/novels.sqlite3
```

## 启动 Web 工作台

```bash
streamlit run app.py
```

浏览器打开 Streamlit 输出的本地地址（通常为 `http://localhost:8501`）。命令行模式仍可使用：

```bash
python main.py
```

## 测试

```bash
python -m unittest discover -s tests -v
```

测试使用临时 SQLite 数据库和 Mock 模型响应，不需要真实 API Key，也不会产生 API 费用。

## 数据与备份

- SQLite 数据库默认保存到 `data/novels.sqlite3`。
- Markdown 和 TXT 导出保存在 `novels/` 下。
- `data/` 和 `novels/` 是本地用户数据目录，不会提交到 Git。
- 请定期备份这两个目录；目前没有内置云同步或账号系统。

## 安全

不要将真实 API Key、个人小说草稿或数据库备份提交到公开仓库。公开仓库只包含无密钥的 `.env.example`。

## 路线图

- [x] OpenAI 兼容模型调用和本地密钥配置
- [x] 命令行生成与章节导出
- [x] Streamlit 浏览器创作工作台
- [x] 多小说项目与 SQLite 本地持久化
- [x] 设定、大纲、章节编辑与 TXT 下载
- [x] 基础单元测试与 CI 工作流
- [x] 可编辑、持久化的长篇记忆与人物关系 / 伏笔追踪基础版\n- [x] 结构化章节摘要、人物关系 / 状态、世界规则与伏笔 SQLite 表\n- [x] 章节生成后自动提取记忆并注入后续章节上下文（最近 5 章摘要）\n- [x] 记忆数据库 UI 管理面板及离线单元测试
- [ ] 自动化设定一致性检查与分层记忆检索
- [ ] 流式生成、断点续写和任务队列
- [ ] 多用户协作、账号权限和云端部署
- [ ] 端到端测试、覆盖率报告和发布流程

## 贡献

欢迎提交 Issue 和 Pull Request。提交前请运行单元测试。

## License

MIT
