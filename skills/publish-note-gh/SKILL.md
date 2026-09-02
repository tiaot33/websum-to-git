---
name: publish-note-gh
description: 用 gh CLI 把一个 Markdown 笔记文件提交到指定 GitHub 仓库（自动生成 `{时间戳}-{安全标题}.md` 文件名、commit message、返回 commit 与网页链接），也能按路径删除已发布的笔记。Use when 需要把生成好的笔记/Markdown 发布到 GitHub、撤销/删除刚发布的笔记，或 websum 流程进入"发布"步骤。
---

# publish-note-gh

前置：`gh auth status` 已登录且 token 有 `repo` scope；`python3`（仅标准库）。所有操作走 `gh api`，不用本地 clone。下文 `<skill-dir>` 指本 SKILL.md 所在目录。

## 目标仓库配置

优先级：命令行参数 > 环境变量 > 默认值。

| 参数 | 环境变量 | 默认 |
|---|---|---|
| `--repo owner/repo` | `WEBSUM_GH_REPO` | 必填 |
| `--branch` | `WEBSUM_GH_BRANCH` | `main` |
| `--dir` | `WEBSUM_GH_DIR` | 仓库根目录 |

用户没说、环境变量也没有时，**问一次**目标仓库，不要猜。

## 发布

```bash
python3 <skill-dir>/scripts/note_gh.py publish \
  --file /tmp/websum/note.md \
  --title "AI 精炼标题" \
  --source "https://example.com/article" \
  --repo owner/repo --branch main --dir notes
# -> {"path": "notes/20251210-010000-AI-精炼标题.md", "commit": "abc123...", "html_url": "https://github.com/..."}
```

- 文件名规则：`YYYYMMDD-HHMMSS-{title 中非字母数字/-/_ 一律替换为 -，截 60 字}.md`；title 为空则用 `note`。
- commit message：`Add note from {source} at {时间戳}`。
- 同名文件已存在会被 GitHub 拒绝（422）；时间戳到秒，正常不会撞。

回复用户时给出：文件路径、commit 前 7 位、`html_url`。

## 删除

```bash
python3 <skill-dir>/scripts/note_gh.py delete --path notes/20251210-010000-xxx.md --repo owner/repo
# -> {"path": "...", "commit": "def456..."}
```

脚本会先取文件 sha 再 DELETE。删除是不可逆操作：只在用户明确要求删除刚发布的那个文件时执行，并在执行前复述路径。

## 只看文件名

```bash
python3 <skill-dir>/scripts/note_gh.py filename --title "AI 精炼标题"
```

## 排错

| 现象 | 处理 |
|---|---|
| `gh: Not Found (404)` | repo 名拼错或 token 无权限；`gh repo view owner/repo` 验证 |
| `422 ... "sha" wasn't supplied` | 目标路径已存在同名文件，换标题或等一秒重试 |
| `Resource not accessible by integration` | token scope 不含 `repo`，`gh auth refresh -s repo` |
