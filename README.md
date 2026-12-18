# AI Novel Generator | AI 小说创作引擎

一个轻量、可配置模型服务的中文 AI 小说创作工具。支持 OpenAI 兼容 Chat Completions API、命令行生成，以及 Streamlit 浏览器创作工作台。

## 当前功能

- OpenAI 兼容模型接口（默认配置为 DeepSeek API，可更换服务商）
- 从本地 `.env` 或环境变量读取 API Key，不将密钥写入源码
- 命令行和浏览器两种使用方式
- 浏览器工作台支持创意设定、世界观、人物卡、故事大纲和章节生成
- 章节单独保存为 UTF-8 Markdown，自动导出整本和分卷 TXT
- 生成中断时保留已完成章节
- 基础自动化单元测试

> 当前工作台是单用户本地 MVP。项目/章节元数据数据库、跨设备同步、长期记忆检索、协作、多用户鉴权和云端部署仍属于后续工作；浏览器会话状态不会自动持久化。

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

复制 `.env.example` 为 `.env`，填写服务商参数：

```dotenv
NOVEL_API_KEY=你的_API_Key
NOVEL_BASE_URL=https://api.deepseek.com/v1
NOVEL_MODEL=deepseek-chat
NOVEL_TIMEOUT=120
NOVEL_OUTPUT_DIR=novels
```

## 启动浏览器工作台

```bash
streamlit run app.py
```

终端会显示本地访问地址，通常为 `http://localhost:8501`。也可以使用命令行版本：

```bash
python main.py
```

## 更换模型服务商

只要服务商兼容 OpenAI Chat Completions API，通常只需修改 `NOVEL_API_KEY`、`NOVEL_BASE_URL` 和 `NOVEL_MODEL`。接口请求地址会自动拼接 `/chat/completions`。不同服务商的模型名称、API 地址和兼容程度可能不同，请以服务商文档为准。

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
- [x] Streamlit 浏览器创作工作台 MVP
- [x] 世界观、人物卡、大纲和章节生成入口
- [ ] 项目/章节数据库与重启后自动恢复
- [ ] 长篇记忆检索、人物关系图谱与设定一致性检查
- [ ] 流式生成、断点续写和任务队列
- [ ] 更多模型适配、CI 自动化和部署方案

## 贡献

欢迎提交 Issue 和 Pull Request。建议在提交前运行单元测试。

## License

MIT
