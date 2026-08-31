---
name: websum
description: 抓取网页、生成 Obsidian 笔记并提交到 GitHub。用户给出 URL、要求总结网页、保存阅读笔记或把文章沉淀到仓库时使用。
---

# WebSum

把网页变成一篇带 YAML front matter 的 Markdown 笔记，再用 `gh` 提交到配置的 GitHub 仓库。

## 何时使用

- 用户发来 `http/https` 链接，要求总结、归档或写入笔记仓库
- 用户说「保存这篇文章」「提炼成笔记」「提交到 GitHub」

不要用这个 skill 做通用浏览或改仓库代码。只处理「网页 → 笔记 → gh 提交」。

## 前置条件

工作目录是本仓库根目录。需要：

1. `config.yaml`（从 `config.example.yaml` 复制）。必填：`llm`、`github.repo`
2. 已登录 GitHub CLI：`gh auth status`
3. 抓动态站需要本机 Chrome + OpenCLI：`opencli doctor`

不要读取或改写 `config.yaml` 里的真实密钥。

## 标准流程

默认一条命令跑完：抓取 → AI 总结 → `gh api` 创建文件。

```bash
uv run python -m websum_to_git.cli --config config.yaml run "$URL"
```

成功时 stdout 是 JSON：`file_path`、`commit_hash`、`github_url`、`summarized`。把 `github_url` 回复给用户。

## 分步流程

需要先看原文、改摘要、或用户只要本地文件时，分步执行：

```bash
# 1. 只抓取，得到 JSON（title / markdown / final_url）
uv run python -m websum_to_git.cli --config config.yaml fetch "$URL" -o /tmp/websum-page.json

# 2. 抓取 + LLM 总结，写出笔记（不提交）
uv run python -m websum_to_git.cli --config config.yaml summarize "$URL" -o /tmp/websum-note.md

# 3. 用 gh 提交已有 Markdown
uv run python -m websum_to_git.cli --config config.yaml publish /tmp/websum-note.md \
  --title "笔记标题" --source "$URL"
```

用户要自己改摘要时：先 `summarize`，按用户意见编辑 `/tmp/websum-note.md`，再 `publish`。不要绕过脚本去手写 `gh api` 的文件内容编码，除非脚本失败。

## 发布约定

- 提交必须走 `gh`（脚本内部调用 `gh api`），不要用 PAT / PyGithub 直接写仓库
- 文件名：`{YYYYMMDD-HHMMSS}-{safe_title}.md`，目录看 `github.target_dir`
- commit message：`Add note from {source} at {timestamp}`
- 不要 `git commit` / `git push` 本项目仓库来保存笔记

## 失败处理

| 现象 | 处理 |
|------|------|
| `未找到 gh` / `gh auth` | 请用户安装 GitHub CLI 并 `gh auth login` |
| `未找到 opencli` / Browser not connected | 请用户安装 OpenCLI 与 Browser Bridge，再 `opencli doctor` |
| 抓取内容过短 | 脚本会跳过 LLM 或走 Defuddle；把结果原样告诉用户 |
| `summarized: false` | 说明原文太短，已保存原文，不是发布失败 |

## 不要做

- 不要启动 Telegram Bot，本项目已去掉 TG
- 不要为了发笔记去改 `main` 或给本仓库开无关 PR
- 不要把 `config.yaml` 提交进 git
