# websum_to_git 模块详细文档

> **导航**: [← 返回项目根目录 CLAUDE.md](../../CLAUDE.md)  
> **更新时间**: 2025-12-10T01:00:11+08:00

本目录包含 WebSum-To-Git 的核心逻辑（Bot 入口、抓取、摘要、发布）。

---

## 包概览

```mermaid
graph LR
    MAIN[src/main.py]
    CLI[cli.py]
    PIPE[pipeline.py]
    FETCH[fetchers/__init__.py]
    HEAD[headless.py]
    OPENCLI[opencli_helper.py]
    STRAT[headless_strategies/*]
    DEFUDDLE[defuddle.py]
    GH_FETCH[fetchers/github.py]
    SHOT[fetchers/screenshot.py]
    CHUNK[markdown_chunker.py]
    LLM[llm_client.py]
    GH[gh_publisher.py]
    CFG[config.py]

    MAIN --> CLI --> PIPE
    PIPE --> FETCH --> GH_FETCH
    FETCH --> HEAD --> STRAT
    HEAD --> OPENCLI
    SHOT --> OPENCLI
    FETCH --> DEFUDDLE
    PIPE --> CHUNK
    PIPE --> LLM
    PIPE --> GH
    PIPE --> TELE
    CLI --> CFG
    PIPE --> CFG
    FETCH --> CFG
```

---

## 模块详解

### config.py - 配置管理

- dataclass: `LLMConfig`、`GitHubConfig`、`DefuddleConfig`、`HttpConfig`、`OpenCLIConfig`，聚合 `AppConfig`。无 Telegram。
- `load_config(path)`：加载 YAML，构建 fast_llm（可选，用于标签/翻译）、defuddle（可选，默认开启，可显式关闭）、http 配置；OpenAI/Responses 默认 base_url=`https://api.openai.com`。
- `_require` 校验必填字段；`max_input_tokens` 默认 10000。

### cli.py - 命令行入口

- 子命令：`fetch`（网页 JSON）、`summarize`（生成笔记不发布）、`publish`（`gh` 提交已有 Markdown）、`run`（抓取+总结+发布）。
- 包装脚本：`scripts/websum`。Agent 约定见 `.cursor/skills/websum/SKILL.md`。

### pipeline.py - 摘要/发布主流程

- 依赖：`fetchers.fetch_page`、`markdown_chunker`、`LLMClient`、`GhPublisher`。
- `process_url(url)`：抓取 → 摘要 → Markdown → `gh api` 发布。
- `build_note_markdown(url)`：只生成笔记，不发布。
- `publish_markdown(...)`：把现成 Markdown 交给 `GhPublisher`。

### fetchers 包概述

- 入口 `fetchers.fetch_page(url, config)`：
  1. 显式路由表（当前内置 GitHub 专用 fetcher）。
  2. OpenCLI 兜底（连接用户 Chrome），命中策略注册表时可定制处理/提取/构建。
  3. Markdown 过短 (< `MIN_CONTENT_FOR_RETRY`=500) 且未显式关闭 defuddle 时，尝试 Defuddle 补抓。
- 常量：`MIN_CONTENT_FOR_RETRY`、`MIN_CONTENT_FOR_SUMMARY`（均 500 字符）。
- 公共结构：`PageContent`（pydantic BaseModel，url/final_url/title/text/markdown/raw_html/article_html/extra_meta），`FetchError`。
- 截图：`capture_screenshot(url)`（OpenCLI 连接用户 Chrome）。

#### headless.py + headless_strategies/*

- 使用 OpenCLI 连接用户 Chrome 抓取；默认后处理 `remove_overlays`（去 Cookie/弹窗），默认滚动触发懒加载。
- 路由注册：`headless_strategies.registry.route(pattern, timeout=None, wait_selector=None, scroll=True)` 装饰器，支持装饰函数（process_page）或类（process/extract/build）。
- `HeadlessConfig`：timeout / wait_selector / scroll；策略可覆盖 post_process、extract、build_content。
- 内置策略：
  - `TwitterStrategy`：等待 tweetText，不滚动；移除登录遮挡，提取作者/正文/互动/图片/视频/引用，构建 Markdown。
  - `process_huggingface`：检测 `iframe.space-iframe` 并跳转到真实应用页面，避免错误滚动。
- `opencli_helper`：调用 `opencli browser <session>`，提供兼容原 Playwright 子集的 Page 适配器；自动滚动、移除悬浮窗，CLI 错误封装为 `FetchError`。
- `html_utils`：Readability 提取、相对链接转绝对、HTML→Markdown（ATX 标题）。

#### defuddle.py

- `fetch_defuddle(url, config)`：Defuddle 代理抓取 Markdown，解析 YAML front matter，支持 `base_url` 自定义和追踪参数剥离；未启用时抛 `FetchError`。

#### github.py

- 基于 PyGithub，路由正则：
  - 仓库主页 `/owner/repo`（含 `/tree`）：获取 README + 基本信息。
  - Issue/PR：正文 + 最多 10 条评论。
  - 代码文件：高亮语言探测（扩展名映射），输出代码块。
  - Gist：所有文件逐个输出。
- `config.github.pat` 可选（公共仓库可不填）；发布笔记不走此模块。

#### screenshot.py

- `capture_screenshot(url, timeout=15, full_page=True)`：OpenCLI 截图，完成后自动清理临时文件。

### markdown_chunker.py

- `split_markdown_into_chunks(text, max_tokens)`：按 Markdown 结构（标题/代码/列表/引用/表格/文本）分段计数。
- `estimate_token_length(text)`：tiktoken(cl100k_base) 估算。
- chunk 规则：遇标题换块、超长段落拆分、保持代码 fence 完整。

### llm_client.py

- Provider: `openai`、`openai-response`、`anthropic`、`gemini`。
- OpenAI：chat.completions，开启 thinking 时注入 extra_body（google/thinking/reasoning_effort），超时 30 分钟。
- Responses：responses.create，支持 reasoning.effort=high。
- Anthropic：messages.create，支持 thinking=True。
- Gemini：按模型自动配置 thinking_budget/level。
- fast_llm 与主 LLM 共享接口，用于标签与翻译。

### gh_publisher.py

- 通过 `gh api -X PUT repos/{repo}/contents/{path}` 创建文件，内容为 base64。
- 不使用 PAT / PyGithub。需要本机已 `gh auth login`。

---

## 数据流（摘要模式）

```mermaid
sequenceDiagram
    participant U as 用户/Agent
    participant CLI as websum CLI
    participant P as Pipeline
    participant F as Fetchers
        participant HF as OpenCLI/策略
    participant DF as Defuddle
    participant MC as markdown_chunker
    participant LC as llm_client
    participant GH as gh_publisher

    U->>CLI: run URL
    CLI->>P: process_url(url)
    P->>F: fetch_page(url)
    F->>HF: OpenCLI 抓取(未命中专用)
    HF-->>F: PageContent(opencli)
    F->>DF: Defuddle 补抓(内容<500 且显式启用)
    DF-->>F: PageContent(defuddle)
    F-->>P: PageContent

    alt 长文本
        P->>MC: split_markdown_into_chunks()
        MC-->>P: chunks[]
        loop 每个 chunk
            P->>LC: generate(final_summary, chunk)
        end
    else 短文本
        P->>LC: generate(final_summary, full text)
    end
    P->>LC: generate(generate_tags)
    LC-->>P: SummaryResult + tags

    P->>GH: gh api PUT contents
    GH-->>P: file_path/commit/web_url
    P-->>CLI: PipelineResult
```

---

## 扩展指南

- **新增 Headless 策略**：在 `fetchers/headless_strategies/custom.py` 中编写，使用 `@route("example.com", wait_selector="...")` 装饰函数或类；可选静态方法 `process`（页面清理）、`extract`（结构化数据）、`build`（自定义 PageContent）。
- **新增专用 Fetcher**：在 `fetchers/__init__.py` 的 `ROUTERS` 添加匹配器 → handler（签名 `handler(url, config) -> PageContent`）。
- **替换/新增 LLM Provider**：在 `config.py` 扩展 provider 值，`llm_client.py` 添加对应 `_generate_with_xxx`。
- **输出格式调整**：修改 `prompts/final_summary.md` 和 `pipeline._build_markdown` 模板。

---

## 测试建议

- fetchers/headless_strategies：Twitter 登录遮挡移除、HuggingFace Space 跳转、滚动/等待行为。
- fetchers/__init__：路由顺序、Defuddle 兜底触发阈值、异常回退。
- fetchers/github.py：仓库/Issue/PR/文件/Gist 路由及缺失 README/评论边界。
- markdown_chunker.py：多级标题、长代码块、空文本、token 估算。
- pipeline.py：短内容跳过摘要/翻译分片/H1 原文标题/标签生成。
- cli.py：fetch / summarize / publish / run。
- llm_client.py：各 provider 调用及 thinking 配置。
- gh_publisher.py：gh api 创建/删除文件。
