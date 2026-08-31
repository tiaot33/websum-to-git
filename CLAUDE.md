<!-- OPENSPEC:START -->
# OpenSpec Instructions

These instructions are for AI assistants working in this project.

Always open `@/openspec/AGENTS.md` when the request:
- Mentions planning or proposals (words like proposal, spec, change, plan)
- Introduces new capabilities, breaking changes, architecture shifts, or big performance/security work
- Sounds ambiguous and you need the authoritative spec before coding

Use `@/openspec/AGENTS.md` to learn:
- How to create and apply change proposals
- Spec format and conventions
- Project structure and guidelines

Keep this managed block so 'openspec update' can refresh the instructions.

<!-- OPENSPEC:END -->

---

# WebSum-To-Git 项目 AI 上下文

> **生成时间**: 2025-12-10T01:00:11+08:00
> **覆盖率**: 100%（核心模块 + Fetcher 策略 + 入口文件已检查）

## 项目概述

**定位**：Skill + CLI 驱动的网页知识沉淀工具。抓取网页 → AI 总结/翻译 → Obsidian Markdown → 用 `gh` 提交到 GitHub。

**核心流程**：用户或 Agent 给出 URL → `websum` CLI → Fetchers（OpenCLI / GitHub / Defuddle）→ LLM 总结 → `gh api` 写仓库。

**技术栈**：
- 运行时：Python 3.13，uv；入口为 `.cursor/skills/websum` + `scripts/websum`
- 抓取：OpenCLI（用户 Chrome）、Headless 策略、Defuddle（可选）
- 发布：GitHub CLI（`gh api`），不使用 PAT 发笔记
- LLM：OpenAI / OpenAI-Response / Anthropic / Gemini
- 工具链：pyright，ruff

## 架构图

```mermaid
flowchart TB
    subgraph 用户入口
        SK[websum Skill]
        CLI[websum CLI]
    end

    subgraph 抓取层
        ROUTER[fetchers/__init__.py]
        HEADLESS[headless.py / OpenCLI]
        STRAT[headless_strategies]
        DEFUDDLE[defuddle.py]
        GH_FETCH[github.py]
    end

    subgraph 核心处理
        PIPE[pipeline.py]
        CHUNK[markdown_chunker.py]
        LLM[llm_client.py]
    end

    subgraph 发布层
        GH[gh_publisher.py]
        CFG[config.py]
    end

    SK --> CLI --> PIPE
    PIPE --> ROUTER
    ROUTER --> GH_FETCH
    ROUTER --> HEADLESS
    HEADLESS --> STRAT
    ROUTER --> DEFUDDLE
    PIPE --> CHUNK
    PIPE --> LLM
    PIPE --> GH
    CLI --> CFG
    PIPE --> CFG
    GH --> GHCLI[gh api]
```

## 模块索引

| 模块 | 路径 | 职责 |
|------|------|------|
| skill | `.cursor/skills/websum/SKILL.md` | Agent 编排约定 |
| cli | `src/websum_to_git/cli.py` | fetch / summarize / publish / run |
| config | `src/websum_to_git/config.py` | llm / github / defuddle / http / opencli |
| pipeline | `src/websum_to_git/pipeline.py` | 抓取→摘要/翻译→Markdown |
| gh_publisher | `src/websum_to_git/gh_publisher.py` | 用 gh 创建/删除仓库文件 |
| fetchers | `src/websum_to_git/fetchers/` | 路由、OpenCLI、GitHub、Defuddle |

**详细模块文档**: → `src/websum_to_git/CLAUDE.md`

## 快速参考

### 运行命令
```bash
./scripts/websum --config config.yaml run 'https://example.com'
uv run ruff check src/
uv run pytest tests/
```

### 入口与调用链
```
cli.main()
  ├── fetch     → fetchers.fetch_page()
  ├── summarize → pipeline.build_note_markdown()
  ├── publish   → gh_publisher via `gh api`
  └── run       → pipeline.process_url()
```

## Markdown 输出格式

- YAML front matter：source/created_at/tags，必要时附带 author/site/published 等抓取元数据。
- 摘要正文：`# {AI 标题}` 起始；内容过短时跳过 LLM，总览提示。
- 原文区：统一使用一级标题；非中文时先输出 `# 原文（中文翻译）`，分隔线后 `# 原文（原语言）`。

```markdown
---
source: https://example.com/article
created_at: 2025.12.10. 01:00
tags:
  - WebSum
  - AI
---

# AI 精炼标题
> 摘要段落...

---
# 原文（中文翻译）
...译文...

---
# 原文（原语言）
...原文...
```

## 工程原则

本项目严格遵循：**KISS / YAGNI / DRY / SOLID**

- **KISS**: 模块划分清晰，每个模块只做一件事
- **YAGNI**: 只实现当前需求，不做未使用的泛化
- **DRY**: HTML 解析、LLM 调用、Git 操作分别封装
- **SOLID**: 单一职责 + 依赖倒置

## 危险操作约束

以下操作 **不得由 AI 自主发起**（详见 `AGENTS.md`）：
- Git commit/push/reset
- 文件删除/批量重命名
- 真实凭证修改

## 文档导航

| 文档 | 用途 |
|------|------|
| [`README.md`](README.md) | 项目总览与使用介绍 |
| [`AGENTS.md`](AGENTS.md) | AI/代理详细约定 |
| [`docs/quickstart.md`](docs/quickstart.md) | 新用户快速上手 |
| [`docs/development.md`](docs/development.md) | 开发者指南 |
| [`openspec/AGENTS.md`](openspec/AGENTS.md) | OpenSpec 框架说明 |
| [`src/websum_to_git/CLAUDE.md`](src/websum_to_git/CLAUDE.md) | 模块级详细文档 |
