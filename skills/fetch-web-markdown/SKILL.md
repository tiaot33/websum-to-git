---
name: fetch-web-markdown
description: 把任意网页 URL 抓取为带元数据的 Markdown 正文。Defuddle 优先，内容不足或失败时降级到 opencli（twitter/hf 适配器、web read、browser extract），GitHub 链接走 gh。Use when 用户给出一个 URL 要求读取、抓取、提取正文、转 Markdown，或其他 skill 需要网页正文作为输入。
---

# fetch-web-markdown

目标：给定 URL，产出 `title` + `markdown` 正文 + 可选元数据（author/site/published/description）。
依赖：`python3`（仅标准库）、`gh`（GitHub 链接时）、`opencli`（降级时才需要）。下文 `<skill-dir>` 指本 SKILL.md 所在目录。

## 第 0 步：归一化 URL（必做，不可跳过）

```bash
URL=$(python3 <skill-dir>/scripts/fetch_defuddle.py "<用户给的原始 URL>" --normalize-only)
```

之后**所有**命令（gh / Defuddle / opencli / 最终 front matter 的 `source`）只允许使用 `$URL`，禁止再粘贴用户原始链接。脚本负责去掉 `utm_*`、`fbclid`、`gclid`、`spm`、`s`、`si` 等；x.com / twitter.com 的 query 整段丢弃（`?s=20&t=...`）。

## 路由（按顺序，命中即停）

1. **github.com / gist.github.com** → 直接用 `gh`，见 [REFERENCE.md#github](REFERENCE.md#github)。
2. **t.me/{频道}/{id}** → `$URL` 追加 `?embed=1` 后走 Defuddle；消息天然很短，**不因 < 500 字降级**，按 [REFERENCE.md#telegram](REFERENCE.md#telegram) 组装；`final_url` 用不带 `embed=1` 的 `$URL`。
3. **其他所有 URL（含 x.com / twitter.com / huggingface.co）** → 先 Defuddle：

```bash
mkdir -p /tmp/websum
python3 <skill-dir>/scripts/fetch_defuddle.py "$URL" > /tmp/websum/page.md
```

   - 退出码 `0`：成功，`/tmp/websum/page.md` 头部是 YAML front matter（`title/source/author/site/published/...`），其余是正文。直接使用。
   - 退出码 `2`（请求失败）或 `3`（正文 < 500 字）：进入第 4 步。
4. **opencli 降级**（需先 `opencli doctor` 为绿）：
   - x.com / twitter.com → `opencli twitter article "$URL" -f json`，失败再 `opencli twitter thread "$URL" --limit 20 -f json`
   - huggingface.co/spaces/{owner}/{name} → 改抓应用直链 `https://{owner}-{name}.hf.space`（见 REFERENCE）
   - huggingface.co/papers/{arxiv-id} → `opencli hf paper <arxiv-id> -f json`
   - 其他 → `opencli web read --url "$URL" --stdout --download-images false`
   - 仍然过短 → `opencli browser websum open "$URL"`，处理遮罩/滚动后 `extract --chunk-size 8000` 循环，最后 `close`
   
   命令细节与参数见 [REFERENCE.md](REFERENCE.md)。

## 判定"不行"的标准

- HTTP 非 2xx、超时、返回空
- 去 front matter 后正文 < 500 字符
- 正文明显是登录墙 / Cookie 提示 / "Enable JavaScript" 之类的占位文本

降级后若正文仍 < 500 字，把现有内容交给下游并标注"内容较短"，不要空手返回。

## 输出约定

交给下游（如 `tech-note-summarize`）时统一提供：

| 字段 | 来源 |
|---|---|
| `title` | front matter `title` / opencli `title` 列 / gh 标题 |
| `final_url` | front matter `source`，否则为第 0 步的 `$URL` |
| `markdown` | 正文（不含 front matter） |
| `author / site / published / description` | 有则带上，没有留空 |

## 注意

- 不要把 `raw_html` 或截图带进上下文，只要 Markdown。
- 长文用 `extract --chunk-size` 分块读取，不要一次 `get html`。
