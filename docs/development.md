# 开发文档

面向二次开发。默认你熟悉 Python、LLM API、GitHub CLI。

## 架构

Skill 编排 CLI，CLI 调用抓取 / 总结 / `gh` 发布：

1. `.cursor/skills/websum/SKILL.md` 约定何时调用哪条命令
2. `websum_to_git.cli`：`fetch` / `summarize` / `publish` / `run`
3. `pipeline.HtmlToObsidianPipeline`：抓取 → 摘要/翻译 → Markdown
4. `gh_publisher.GhPublisher`：`gh api` 创建/删除仓库文件

## 模块

- `cli.py`：命令行入口
- `config.py`：`AppConfig`；不再包含 Telegram
- `pipeline.py`：摘要、标签、翻译、拼装 Markdown
- `gh_publisher.py`：只通过 `gh` 写 GitHub
- `fetchers/`：GitHub 专用 → OpenCLI → 可选 Defuddle
- `llm_client.py`：OpenAI / Anthropic / Gemini

已删除：Telegram Bot、任务队列、Telegraph、PyGithub 发布。

## 本地开发

```bash
uv sync
cp config.example.yaml config.yaml
uv run pytest tests/
uv run ruff check src/ tests/
```

抓取动态页需要本机 `opencli doctor` 为绿。发布需要 `gh auth login`。

## 发布策略

`GhPublisher` 调用：

```text
gh api -X PUT repos/{owner}/{repo}/contents/{path}
```

body 含 `message` / `content`(base64) / `branch`。文件名 `{timestamp}-{safe_title}.md`。

## 测试建议

- cli：fetch 写 JSON、publish 打印 github_url
- gh_publisher：PUT/DELETE 参数与 base64 内容
- fetchers：路由、Defuddle 阈值、OpenCLI 适配器
- pipeline：429 重试、短内容跳过摘要
