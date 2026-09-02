# 输出 Markdown 模板

## Front matter

```yaml
---
source: https://example.com/article        # final_url
created_at: 2025.12.10. 01:00              # 本地时间，格式 YYYY.MM.DD. HH:MM
author: Jane Doe                            # 以下可选字段：有值才写，顺序固定
site: Example Blog
domain: example.com
published: 2025-12-01
language: en
description: 一句话描述
word_count: 1234
tags:
  - Python
  - FastAPI
---
```

## 正常流程（正文 ≥ 500 字）

原文为中文：

```markdown
# {AI 精炼标题}

{摘要正文（final_summary 输出去掉第一行）}

---

# 原文

{原文 Markdown}
```

原文非中文：

```markdown
# {AI 精炼标题}

{摘要正文}

---

# 原文（中文翻译）

{译文}

---

# 原文（原语言）

{原文 Markdown}
```

## 短内容（正文 < 500 字，跳过摘要）

中文：

```markdown
# {原标题}

> ⚠️ 内容较短，未生成 AI 摘要

{原文 Markdown}
```

非中文：

```markdown
# {原标题}

> ⚠️ 内容较短，未生成 AI 摘要

# 中文翻译

{译文}

---

# 原文

{原文 Markdown}
```

## 完整示例

```markdown
---
source: https://example.com/article
created_at: 2025.12.10. 01:00
tags:
  - WebSum
  - AI
---

# AI 精炼标题

> 摘要 3-5 句...

## 1. 核心概念与术语
- **概念**：定义

## 2. 核心逻辑与内容拆解
...

---

# 原文（中文翻译）

...

---

# 原文（原语言）

...
```

文件末尾保留一个换行。
