# AI Novel Generator | AI 小说创作引擎

一个轻量、可配置模型服务的中文 AI 小说生成工具。支持通过 OpenAI 兼容的 Chat Completions API 生成章节，并将章节保存为 Markdown、合并导出为 TXT。

## 当前功能

- OpenAI 兼容模型接口（默认配置为 DeepSeek API，可更换服务商）
- API Key 从环境变量读取，不将密钥写入源码
- 可设置小说关键词、题材和章节数量
- 每章单独保存为 UTF-8 Markdown
- 自动导出整本小说和每 10 章分卷 TXT
- 生成中断时保留已完成章节
- 基础自动化单元测试

> 本项目当前是命令行 MVP。长篇记忆、人物/世界观管理、Web 工作台、流式生成和多用户数据库仍在后续路线图中，不应将其误认为已实现功能。

## 环境要求

- Python 3.10+
- 一个 OpenAI 兼容模型服务的 API Key

## 快速开始

```bash
git clone https://github.com/dyytom/ai-novel-generator.git
cd ai-novel-generator
python -m venv .venv
```

激活虚拟环境：

- Windows PowerShell：`.venv\\Scripts\\Activate.ps1`
- macOS / Linux：`source .venv/bin/activate`

安装依赖并配置环境变量：

```bash
pip install -r requirements.txt
```

复制 `.env.example` 为 `.env`，然后填写模型服务商提供的参数：

```dotenv
NOVEL_API_KEY=你的_API_Key
NOVEL_BASE_URL=https://api.deepseek.com/v1
NOVEL_MODEL=deepseek-chat
NOVEL_TIMEOUT=120
NOVEL_OUTPUT_DIR=novels
```

程序通过环境变量读取配置。若你不使用 dotenv 工具，可在启动前自行设置这些环境变量；项目不会自动解析 `.env` 文件。

运行：

```bash
python main.py
```

按提示输入关键词、题材和章节数量（1-100）。生成文件默认写入 `novels/`。

## 更换模型服务商

只要服务商兼容 OpenAI Chat Completions API，通常只需修改：

- `NOVEL_API_KEY`
- `NOVEL_BASE_URL`（填写 API 根地址，通常以 `/v1` 结尾）
- `NOVEL_MODEL`

接口请求地址会自动拼接 `/chat/completions`。不同服务商的模型名称、API 地址和兼容程度可能不同，请以服务商文档为准。

## 测试

```bash
python -m unittest discover -s tests -v
```

## 安全说明

- 不要将真实 API Key 提交到 GitHub。
- `.env` 已加入 `.gitignore`；公开仓库只保留无密钥的 `.env.example`。
- API Key 应由你从所选模型服务商官方渠道申请和管理。

## 路线图

- [x] 真实 OpenAI 兼容 API 调用
- [x] 环境变量配置与密钥保护
- [x] 章节保存、整本导出和分卷导出
- [x] 基础单元测试
- [ ] 小说项目、人物卡和世界观设定管理
- [ ] 大纲规划与长篇上下文记忆
- [ ] Web 创作工作台与章节编辑器
- [ ] 流式生成、断点续写和任务队列
- [ ] 更多模型适配与 CI 自动化

## 贡献

欢迎提交 Issue 和 Pull Request。建议在提交前运行单元测试。

## License

MIT
