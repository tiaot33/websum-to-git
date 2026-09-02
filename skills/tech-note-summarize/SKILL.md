---
name: tech-note-summarize
description: 把网页正文 Markdown 加工成 Obsidian 风格的技术学习笔记：AI 精炼标题、高密度结构化摘要、英文标签、非中文原文的中文翻译，并按固定模板拼出带 YAML front matter 的完整 Markdown 文件。Use when 拿到网页正文需要生成摘要/学习笔记、生成 tags、翻译原文，或 websum 流程进入"总结"步骤。
---

# tech-note-summarize

输入：`title`、`final_url`、`markdown` 正文，以及可选的 `author/site/published/description`（来自 `fetch-web-markdown`）。
输出：一个完整 Markdown 文件，写到 `/tmp/websum/note.md`，模板见 [FORMAT.md](FORMAT.md)。

## 步骤

1. **判断是否需要摘要**：正文（去 front matter）< 500 字符 → 跳过摘要，走 FORMAT.md 的"短内容"分支，标题用原标题。
2. **生成摘要**：完整阅读 [prompts/final_summary.md](prompts/final_summary.md)，以其中的角色、处理逻辑和输出结构为准生成学习笔记。
   - 输出第一行是纯文本精炼标题（≤ 15 字，无 Markdown 标记），其余为正文。
   - 图片 `![alt](src)` 与链接 `[text](url)` 必须原样保留在相关位置。
   - 正文很长时按一级/二级标题切成若干段分别总结，再按 `## 第 N 部分` 拼接，共用第一段的标题。
3. **生成标签**：按 [prompts/generate_tags.md](prompts/generate_tags.md)，输入为精炼标题 + 摘要前 2000 字，产出 5–10 个英文标签，去掉标签内空格。
4. **语言检测**：中文字符 > 45 个，或中文占字母+中文总数 > 30% → 视为中文；无字母无中文也视为中文。
5. **非中文则翻译**：按 [prompts/translate_to_chinese.md](prompts/translate_to_chinese.md) 翻译全文，保留 Markdown 结构，代码块只译注释。超长时按标题分段翻译后用空行拼接。
6. **拼装**：按 FORMAT.md 写文件。`created_at` 用当前本地时间 `YYYY.MM.DD. HH:MM`；front matter 字段顺序固定为 `source, created_at, [author, site, domain, published, language, description, word_count], tags`。

## 约束

- 摘要必须客观、零废话、高信息密度，禁止主观评价与营销语——细则全在 `final_summary.md`，不要凭印象缩写。
- 推断出的概念标注 `(推断)`。
- 原文区一律用一级标题 `# 原文…`，不要改成二级。
- 不要在 front matter 之外再输出一份 YAML；抓取阶段带来的 front matter 只取字段，不原样粘贴。
- 摘要与原文之间、译文与原文之间用 `---` 分隔。
