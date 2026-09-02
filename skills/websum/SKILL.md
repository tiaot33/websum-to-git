---
name: websum
description: 一条命令把网页链接变成 GitHub 上的 Obsidian 技术笔记：抓取正文（Defuddle → opencli → gh）、生成高密度中文学习笔记与标签、非中文原文附中文翻译、提交到 GitHub 并返回链接。Use when 用户发来一个 URL 说"总结/收藏/存到 GitHub/记笔记/websum"，或要求删除上一次 websum 发布的笔记。
---

# websum

agent 自己充当 LLM，网页抓取用 Defuddle / opencli，GitHub 用 gh。本 skill 只负责编排，依赖以下三个 skill（按名字加载，需一并安装）：`fetch-web-markdown`、`tech-note-summarize`、`publish-note-gh`。

## 流程

```
URL ──▶ fetch-web-markdown ──▶ tech-note-summarize ──▶ publish-note-gh ──▶ 回复链接
```

1. **抓取** → 加载并执行 skill `fetch-web-markdown`
   产出 `title / final_url / markdown / 元数据`。GitHub 链接走 gh，其他先 Defuddle，不行再 opencli。
2. **总结** → 加载并执行 skill `tech-note-summarize`
   写出 `/tmp/websum/note.md`（front matter + 摘要 + 原文/译文）。
3. **发布** → 加载并执行 skill `publish-note-gh`
   `note_gh.py publish` 提交到目标仓库，拿到 `path / commit / html_url`。

开始前 `mkdir -p /tmp/websum`。多个 URL 顺序处理，每个独立产出一份笔记。

## 回复格式

成功且做了摘要：

```
✅ 处理完成
📁 文件: `notes/20251210-010000-标题.md`
🔖 Commit: `abc1234`
📂 GitHub: https://github.com/owner/repo/blob/main/notes/...
```

正文 < 500 字（跳过摘要）时首行改为 `⚠️ 内容较短，已保存原文`。
失败时说明卡在哪一步（抓取 / 总结 / 发布）和原始错误，不要吞掉。

## 删除

用户说"删掉刚才那个 / 撤销上一次"时，用本轮对话里记住的 `path` 调 `note_gh.py delete`，执行前复述路径确认。

## 前置检查（首次使用或报错时）

```bash
gh auth status                 # 已登录、有 repo scope
python3 --version              # 3.10+
opencli doctor                 # 仅在 Defuddle 失败需要降级时才需要
echo $WEBSUM_GH_REPO           # 目标仓库；没有就问用户
```

## 已知限制

- 只做"抓取 → 笔记 → GitHub"，不做截图、不生成 Telegraph 等预览页。
- Twitter / X 走 `opencli twitter`，需要 Chrome 已登录 X；未登录时只能拿到 Defuddle 的结果（通常失败）。
- 临时文件放 `/tmp/websum`，仅支持 macOS / Linux。
