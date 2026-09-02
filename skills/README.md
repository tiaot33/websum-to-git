# WebSum Skills

把 WebSum-To-Git 的"网页 → AI 笔记 → GitHub"流程拆成 4 个 agent skill（任何读取 `SKILL.md` 的 agent 均可用：Cursor、Claude Code 等）。浏览器抓取用 [opencli](https://github.com/jackwener/OpenCLI)，GitHub 用 [gh](https://cli.github.com/)，agent 本身充当 LLM。

| skill | 职责 | 依赖 |
|---|---|---|
| [`websum`](websum/SKILL.md) | 编排入口：URL → 抓取 → 总结 → 发布 | 下面三个 skill |
| [`fetch-web-markdown`](fetch-web-markdown/SKILL.md) | URL → Markdown 正文 + 元数据（Defuddle → opencli；GitHub 走 gh） | python3、gh；降级时 opencli |
| [`tech-note-summarize`](tech-note-summarize/SKILL.md) | 摘要 / 标签 / 翻译 / 拼装 Markdown | 无 |
| [`publish-note-gh`](publish-note-gh/SKILL.md) | `gh api` 创建 / 删除仓库文件 | python3、gh（`repo` scope） |

每个 skill 目录自包含（SKILL.md + 参考文档 + 标准库 Python 脚本），可单独拷贝到别的机器；`websum` 按 skill **名字** 引用另外三个，需一并安装。

## 安装

agent 只扫描固定目录（Cursor / Claude Code：`~/.agents/skills`、`~/.claude/skills`，或项目内 `.agents/skills`、`.claude/skills`），`<repo>/skills` 本身不会被自动发现，需要软链或拷贝：

```bash
# 全局（推荐）
mkdir -p ~/.agents/skills
for s in websum fetch-web-markdown tech-note-summarize publish-note-gh; do
  ln -sfn "$(pwd)/skills/$s" ~/.agents/skills/$s
done

# 或仅本项目内
mkdir -p .agents/skills
for s in websum fetch-web-markdown tech-note-summarize publish-note-gh; do
  ln -sfn "../../skills/$s" .agents/skills/$s
done

# 跨机：直接 scp/复制 skills/<name> 目录到目标机器的 ~/.agents/skills/
```

## 运行前置

- macOS / Linux（临时文件放 `/tmp/websum`）
- `python3` 3.10+，脚本只用标准库
- `gh auth login`，token 含 `repo` scope（发布）与 `gist` scope（抓 Gist）
- 可选：`npm i -g @jackwener/opencli` + Chrome 安装 OpenCLI 扩展，`opencli doctor` 全绿；仅在 Defuddle 抓不到（如 Twitter/X、SPA 页面）时需要

目标仓库通过环境变量给默认值，未设置时 agent 会询问：

```bash
export WEBSUM_GH_REPO=owner/repo
export WEBSUM_GH_BRANCH=main
export WEBSUM_GH_DIR=notes
```

## 用法

- `websum https://example.com/article` → 抓取、总结、发到 GitHub，返回链接
- `帮我读一下 https://...` → 只触发 `fetch-web-markdown`
- `把 /tmp/websum/note.md 发到 GitHub` → 只触发 `publish-note-gh`
- `删掉刚才那篇` → `publish-note-gh` 的 delete

## 与 `src/` 的对应关系

`src/websum_to_git/` 是原 Telegram Bot 实现，skills 是其"去服务化"版本，两者独立运行。修改提示词时 `tech-note-summarize/prompts/` 与 `src/websum_to_git/prompts/` 需同步。

| 原模块 | skill 中的替代 |
|---|---|
| `bot.py` / `task_queue.py` / `telegraph_client.py` / `screenshot.py` | 移除（agent 对话即入口；不再做预览与截图） |
| `llm_client.py` / `markdown_chunker.py` / `config.py` | 移除（agent 即 LLM） |
| `prompts/*.md` + `pipeline._build_markdown` | `tech-note-summarize/prompts/` + `FORMAT.md` |
| `fetchers/github.py`（PyGithub） | `gh` 命令（`fetch-web-markdown/REFERENCE.md`） |
| `fetchers/defuddle.py` + `url_utils.py` | `fetch-web-markdown/scripts/fetch_defuddle.py` |
| `fetchers/headless.py` + `camoufox_helper.py` | `opencli web read` / `browser extract` |
| `headless_strategies/twitter.py` | `opencli twitter article\|thread` |
| `headless_strategies/telegram.py` | `t.me/...?embed=1` + Defuddle |
| `headless_strategies/custom.py`（HF Space） | `{owner}-{name}.hf.space` 直链 + `web read` |
| `github_client.py` | `publish-note-gh/scripts/note_gh.py` |
