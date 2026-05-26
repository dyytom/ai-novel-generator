# 📚 AI Novel Generator | AI小说自动生成器

[![license](https://img.shields.io/github/license/dyytom/ai-novel-generator)](LICENSE)
[![stars](https://img.shields.io/github/stars/dyytom/ai-novel-generator?style=social)](https://github.com/dyytom/ai-novel-generator/stargazers)
[![issues](https://img.shields.io/github/issues/dyytom/ai-novel-generator)](https://github.com/dyytom/ai-novel-generator/issues)
[![python](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org/)

---

## 🌟 项目简介 | Introduction

AI Novel Generator 是一个开源的自动小说生成工具，支持接入本地/免费/开源大模型（如 Deepseek、Gemini、ChatGLM 等），面向网络小说、高产写作、AI辅助创作等应用场景。

---

## 🚀 项目亮点 | Features

- 支持2-3关键词+类型，1秒自动生成5-10章节
- 本地目录输出，自动合并章节TXT
- 框架开放，自由对接你喜欢的大语言模型
- 命令行界面，无需API key，开箱即用
- 完善注释及中英文文档，适合二次开发/学习

---

## 📦 目录结构 | Directory

```
ai-novel-generator/
├── main.py                 # 命令行入口
├── generator/
│   ├── model_api.py        # 模型调用统一入口
│   └── chapter_maker.py    # 章节生成与合并工具
├── novels/                 # 小说输出文件夹
├── requirements.txt        # 依赖包
└── README.md
```

---

## 🔥 效果演示 | Demo

<details>
<summary>点击打开输出示例</summary>

```
请输入2-3个关键词：
> 悬疑 青春 校园
请选择小说类型（留空随机）：
> 校园
本次将生成 8 章

（章节内容自动生成，并保存在 novels/ 文件夹）
```
</details>

---

## 🛠️ 快速开始 | Quick Start

1. 克隆项目 & 安装依赖

    ```bash
    git clone https://github.com/dyytom/ai-novel-generator.git
    cd ai-novel-generator
    pip install -r requirements.txt
    ```

2. 运行主程序

    ```bash
    python main.py
    ```

3. 根据提示输入关键词和类型，即可在`novels/`目录看到每章和合并后的TXT文件

---

## 🤖 模型接入方式 | How to Plug Your Model

1. 打开 `generator/model_api.py`

   - 你可自由替换 `generate_chapter` 函数逻辑为任意本地 / 第三方云大模型接口
   - 示例（以本地 http 服务为例）：

    ```python
    import requests

    def generate_chapter(prompt, index):
        r = requests.post('http://localhost:8000/generate', json={'prompt': prompt})
        return r.json()['text']
    ```

2. 集成 Huggingface、ChatGLM、qwen、deepseek、Gemini、Moonshot、阿里千问等都非常方便！

---

## 🧩 常见问题 FAQ

- **如何保证安全？**
    - 本项目无任何内嵌 API key/密码
    - 仅本地写文件、零安全风险
    - 开源协议 MIT

- **可以自己二次开发吗？**
    - 代码结构极简清晰，适合魔改或当写小说骨架

- **如何云部署？**
    - 项目不需要远程依赖，可随时在本地/服务器上运行

---

## 🤝 开源贡献 | Contributing

- 欢迎提交 PR 或 Issue 改进项目
- 如需贡献大模型适配/演示，可补充`model_api.py`用法
- 建议附加测试代码和中英文注释

---

## 📮 联系交流

- **Issues** 欢迎直接提交
- 邮箱联系：3974394625@qq.com
- 也可在 Discussions 区参与交流

---

## 📝 License

MIT License，完全开源自由使用！

---小白第一个公开项目欢迎提意见修改

> 如果你喜欢这个项目，欢迎 Star & Fork，让更多人看到你的作品！
