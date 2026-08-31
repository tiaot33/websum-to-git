# WebSum-To-Git

把网页抓下来，用 LLM 总结成 Obsidian 友好的 Markdown，再通过 `gh` 提交到 GitHub。

入口是 **Cursor Skill + CLI 脚本**，不再提供 Telegram Bot。

## 核心流程

1. 用 OpenCLI 连接本机已登录的 Chrome（或 GitHub / Defuddle 专用抓取）取出正文
2. 调用 LLM 生成摘要、标签；非中文原文会翻译
3. 用 `gh api` 把笔记写进配置的仓库目录

## 快速开始

```bash
# 1. 依赖
uv sync
npm install -g @jackwener/opencli
# 安装 GitHub CLI 后登录
gh auth login
opencli doctor

# 2. 配置（不要提交真实密钥）
cp config.example.yaml config.yaml

# 3. 一条命令：抓取 + 总结 + 提交
uv run python -m websum_to_git.cli --config config.yaml run 'https://example.com/article'
# 或
./scripts/websum --config config.yaml run 'https://example.com/article'
```

分步：

```bash
./scripts/websum fetch "$URL" -o /tmp/page.json
./scripts/websum summarize "$URL" -o /tmp/note.md
./scripts/websum publish /tmp/note.md --title "标题" --source "$URL"
```

Cursor / 其他 Agent 请加载 [`.cursor/skills/websum/SKILL.md`](.cursor/skills/websum/SKILL.md)。

## 配置要点

- `llm`：必填，用于摘要
- `github.repo`：必填笔记仓库；发布走 `gh`，不需要 PAT
- `github.pat`：仅在抓取 GitHub 页面时可选
- `opencli`：连接用户 Chrome
- `defuddle`：短内容兜底，默认开启

详见 `config.example.yaml` 与 `docs/quickstart.md`。

## 运行环境

- Python 3.13
- [GitHub CLI](https://cli.github.com/) 且已 `gh auth login`
- 动态网页：Chrome + [OpenCLI](https://github.com/jackwener/opencli) Browser Bridge
- 能访问你配置的 LLM 服务

## 设计原则

KISS / YAGNI / DRY / SOLID。抓取、总结、`gh` 发布分开封装；Skill 只编排脚本，不重复实现业务。
