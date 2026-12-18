# 贡献指南 (Contributing)

感谢你关注 **AI Novel Generator**！欢迎任何形式的贡献，包括 Bug 反馈、功能建议、Prompt 模板优化与代码提交。

## 本地开发流程

1. Fork 本仓库并克隆到本地：
   ```bash
   git clone https://github.com/dyytom/ai-novel-generator.git
   cd ai-novel-generator
   pip install -r requirements.txt
   ```
2. 创建特性分支：
   ```bash
   git checkout -b feat/your-feature-name
   ```
3. 运行全量测试，确保无回归：
   ```bash
   pytest -v
   ```
4. 提交清晰的 Commit 信息并发起 Pull Request。

## 代码与安全规范

- 请勿将包含真实 `api_key` 的 `.env` 或 `config.json` 提交到仓库。
- 新增接口或流水线功能时，请在 `tests/` 中补充对应的离线单元测试（使用 `provider="demo"` 或 Mock，保证 CI 无需外网即可通过）。
