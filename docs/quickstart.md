# 快速开始

面向只想先跑起来的使用者。

## 1. 准备环境

```bash
git clone <your-fork-or-repo-url>
cd websum-to-git
uv sync
```

浏览器抓取：

```bash
npm install -g @jackwener/opencli
opencli doctor
```

Chrome 安装 [OpenCLI Browser Bridge](https://chromewebstore.google.com/detail/opencli/ildkmabpimmkaediidaifkhjpohdnifk)，并保持已登录目标站点。

GitHub 提交：

```bash
gh auth login
gh auth status
```

## 2. 配置

```bash
cp config.example.yaml config.yaml
```

必填：`llm.api_key`、`llm.model`、`github.repo`。发布笔记不需要 GitHub PAT。

## 3. 使用

```bash
# 抓取 + 总结 + gh 提交
./scripts/websum --config config.yaml run 'https://example.com/article'

# 只要本地 Markdown
./scripts/websum summarize 'https://example.com/article' -o note.md

# 已有 Markdown，只提交
./scripts/websum publish note.md --title "标题" --source 'https://example.com/article'
```

成功时 `run` / `publish` 打印 JSON，含 `github_url`。

在 Cursor 里把链接交给 Agent，并启用 `websum` skill，流程相同。

## 4. 在 Obsidian 中查看

把笔记仓库当作 Vault（或子目录）。`github.target_dir` 下会看到 `{时间戳}-{标题}.md`，含 front matter、摘要和原文。
