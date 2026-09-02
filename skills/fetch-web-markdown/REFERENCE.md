# fetch-web-markdown 参考

## GitHub

用 `gh`（已登录，需 `repo`/`gist` scope）。所有输出组装成 Markdown，标题规则见表后。

| URL 形态 | 命令 | 组装 |
|---|---|---|
| `github.com/{o}/{r}`（含 `/tree/...`） | `gh repo view {o}/{r} --json nameWithOwner,description,stargazerCount,forkCount,primaryLanguage` + `gh api repos/{o}/{r}/readme -H "Accept: application/vnd.github.raw+json"` | `# {nameWithOwner}` / `> description` / `**语言** \| **Stars** \| **Forks**` / `## README` |
| `.../issues/{n}` | `gh issue view {n} -R {o}/{r} --json title,body,state,author,createdAt,labels,comments` | `# title` / 状态·作者·时间·标签 / body / `## 评论`（最多 10 条，每条 `### @login`） |
| `.../pull/{n}` | `gh pr view {n} -R {o}/{r} --json title,body,state,author,createdAt,labels,comments` | 同上，类型标 PR |
| `.../blob/{ref}/{path}` | `gh api "repos/{o}/{r}/contents/{path}?ref={ref}" -H "Accept: application/vnd.github.raw+json"` | `# {filename}` / 仓库·路径·分支 / 按扩展名标语言的代码块 |
| `gist.github.com/{user}/{id}` | `gh api gists/{id} --jq '.description, (.files \| to_entries[] \| "## \(.key)\n```\(.value.language // "" \| ascii_downcase)\n\(.value.content)\n```")'` | `# Gist by @{owner}` + 逐文件代码块 |

标题：仓库 `{o}/{r} - GitHub 仓库`；Issue/PR `{title} · Issue #{n} · {o}/{r}`；文件 `{filename} · {o}/{r}`；Gist `Gist: {description or id}`。

## Defuddle

- 端点：`https://defuddle.md/<去协议头的 URL>`，脚本 `scripts/fetch_defuddle.py` 已封装。
- 自托管实例：`--base-url https://your-defuddle.example.com`。
- 返回的 front matter 常见字段：`title, source, author, site, domain, published, language, description, word_count`。

## Telegram（t.me）

`t.me/{频道}/{id}` 本身只是带"View in Telegram"的壳；追加 `?embed=1` 后消息是服务端渲染的，Defuddle 或 `curl` 都能直接拿到，不需要浏览器：

```bash
python3 <skill-dir>/scripts/fetch_defuddle.py "https://t.me/telegram/300?embed=1"
# 退出码 3（正文短）是正常的，直接使用
```

Defuddle 结果里会混入头像、"VIEW IN TELEGRAM"、分页链接等噪音，需要手动挑出：消息正文（加粗/链接保留）、频道名与链接、发布时间、浏览量、链接预览卡片（若有）。按以下格式组装：

```markdown
> {消息正文，换行保留}

---
**引用链接**:
- **来源**: {site_name}
- **标题**: [{title}]({url})
- **摘要**: {description}
---

**频道**: [{author_name}]({author_link})
**发布时间**: {datetime}
**浏览量**: {views}

[查看原消息]({原 URL，不带 embed=1})
```

标题：`{频道名}: {正文前 50 字}`。若 Defuddle 不可用，`curl -A "Mozilla/5.0" "https://t.me/{ch}/{id}?embed=1"` 后取 `.tgme_widget_message_text`、`.tgme_widget_message_owner_name`、`.tgme_widget_message_date time[datetime]`、`.tgme_widget_message_views`、`.tgme_widget_message_link_preview`。

## opencli

前置：`npm i -g @jackwener/opencli`，Chrome 装好 OpenCLI 扩展，`opencli doctor` 全绿。运行时先 `opencli list -f json | jq` 确认命令仍存在，不要凭记忆。

### Twitter / X（COOKIE 策略，Chrome 需已登录 X）

```bash
opencli twitter article "<status url>" -f json   # 长文 Article：title/author/content/url
opencli twitter thread "<status url>" --limit 20 -f json   # 普通推文：原推 + 回复，含 media_urls/card/quoted_tweet
```

组装 Markdown 的格式：front matter 里 `author: "Name (@handle)"`、`date`、`source: "X (Twitter)"`、`url`；正文后加 `*原文发布于 X (Twitter)：{url}*`。图片用 `![图片](url)`，视频用 `[🎬 视频](url)`，链接卡片用 `> 📎 **[title](href)**`。

### HuggingFace

- 模型卡 / 数据集卡 / 博客：服务端渲染，Defuddle 通常直接成功，无需特殊处理。
- **Space**（`huggingface.co/spaces/{owner}/{name}`）：页面本身只是壳，真正内容在 iframe 里的应用。按规则拼应用直链后用 `web read`（Gradio/Streamlit 需要 JS）：

```bash
# owner 与 name 转小写，`.` 和 `_` 换成 `-`
opencli web read --url "https://{owner}-{name}.hf.space" --stdout --download-images false --wait-until networkidle
```

  直链 404 说明 Space 已下线或改名，回退到 Space 壳页面的 Defuddle 结果（README 部分）。
- **论文**（`huggingface.co/papers/{arxiv-id}`）：`opencli hf paper <arxiv-id> -f json`，得到标题 / 摘要 / 作者 / 关键词。
- `opencli hf models|spaces|datasets|top` 是排行榜/搜索命令，不是按 URL 读页面，不要用于抓取。

### 通用页面

```bash
opencli web read --url "<url>" --stdout --download-images false
# SPA / AJAX 壳页面
opencli web read --url "<url>" --stdout --download-images false \
  --wait-until networkidle --wait-for "article, main" --diagnose
```

`web read` 输出列 `title/author/publish_time` 映射到元数据。

### 兜底：browser extract

```bash
opencli browser websum open "<url>"
opencli browser websum wait selector "article, main, body" --timeout 15000
opencli browser websum extract --chunk-size 8000
# 若返回 next_start_char 非 null，继续：
opencli browser websum extract --start 8000 --chunk-size 8000
opencli browser websum close
```

`extract` 前的两步通用处理：

- **移除遮罩**：`state` 后找文本为 accept / agree / allow / 同意 / 接受 / 知道了 / got it 的按钮 `[N]`，`click N`；仍有遮挡就 `find --css "#onetrust-banner-sdk, .fc-consent-root, [class*='cookie-consent'], [class*='cookie-notice'], .cc-window"` 确认后忽略它们，`extract --selector "article, main"` 绕开。
- **懒加载**：`extract` 前 `scroll down --amount 1500` 重复 3–5 次并 `wait time 1`，直到 `state` 的 scroll 提示显示到底。

不要用 `screenshot`。
