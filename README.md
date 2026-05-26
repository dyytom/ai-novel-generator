# AI 小说自动生成器（AI Novel Generator）

## 项目简介 | Project Introduction
本项目是一个利用开源大模型（如 Deepseek-v4, Gemini 等）自动生成小说的 Python 工具。适合需要大量生成小说内容的作家、平台、爱好者。

This project is a Python tool for automatic novel generation using open-source large language models (such as Deepseek-v4, Gemini, etc). It's suitable for writers, platforms, and enthusiasts who need mass-produced novel content.

## 功能特点 | Features
- 每次运行可自动生成 5~10 章
- 每 10 章整理为 1 个 TXT 文件，每 100 章合并为总文件
- 根据热门小说App类型生成内容，可用 2-3 个关键词引导
- 命令行操作，安全可靠，无需API KEY（调用本地或免费接口）
- 完整中英文用法说明

- Generate 5-10 chapters per run automatically
- Combine 10 chapters into one TXT, 100 chapters into a large file
- Generate content based on popular app novel types, with 2-3 keywords as prompt
- Command-line operation, secure and requires no API KEY (uses local or free API)
- Bilingual documentation (Chinese & English)

## 目录结构 | Directory Structure
```
ai-novel-generator/
├── main.py                # 命令行入口 | CLI entry
├── generator/
│   ├── model_api.py       # 模型调用 | LLM API
│   └── chapter_maker.py   # 章节生成逻辑 | Chapter generator
├── novels/                # 小说章节和整合文件 | Output
│   ├── chapter_01.md
│   ├── 10_chapters.txt
│   └── 100_chapters.txt
├── requirements.txt       # 依赖 | Dependencies
└── README.md
```

## 环境准备 | Setup
1. 安装Python 3.8及以上
2. 建议虚拟环境
3. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```

1. Install Python 3.8+
2. (Optional) Setup venv
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## 快速开始 | Quick Start
1. 运行主程序（输入2-3个关键词，选择类型，自动生成章节）：

   ```bash
   python main.py
   ```

2. 生成内容在 novels/ 目录，可以直接查看每个章节和合并的TXT。

1. Run the main program (enter 2-3 keywords and select type for automatic generation):

   ```bash
   python main.py
   ```

2. Generated content is in the novels/ folder, you can directly view each chapter and the merged TXT.

## 配置模型 | Model Setup
- 推荐使用 Deepseek-v4 / Gemini / 其他本地大模型，参见 model_api.py 说明。
- 如果有本地大模型或API服务，修改 model_api.py 中相关配置即可。
- 完全免费，无API KEY需求。

- Suggested: Deepseek-v4, Gemini, or other local LLMs (see model_api.py).
- If you have a local model or API service, update configurations in model_api.py.
- It's totally free, no API key required.

## 常见问题 | FAQ
- **如何切换模型？** 参考 generator/model_api.py，支持多种免费大模型服务。
- **章节数量和保存位置？** 每次自动管理
- **如何自定义风格？** 输入不同关键词或自定义类型

- **How to change LLM?** See generator/model_api.py, multiple open/free LLMs supported
- **Chapters and file management?** All automatic
- **Custom style?** Use different prompts/keywords or genres

## 许可 | License
本项目采用 MIT 协议。

This project is under the MIT License.
