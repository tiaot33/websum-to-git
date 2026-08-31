from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class LLMConfig:
    provider: str
    api_key: str
    model: str
    base_url: str | None = None
    enable_thinking: bool = True
    max_input_tokens: int = 10000


@dataclass
class GitHubConfig:
    repo: str  # e.g. "owner/repo"
    branch: str = "main"
    target_dir: str = ""
    # 仅给 GitHub 页面抓取用；发布笔记走 `gh`，不需要 PAT
    pat: str = ""


@dataclass
class HttpConfig:
    verify_ssl: bool = True


@dataclass
class DefuddleConfig:
    enabled: bool = True
    base_url: str | None = None
    strip_tracking: bool = True


@dataclass
class OpenCLIConfig:
    binary: str = "opencli"
    window: str = "background"
    cdp_endpoint: str | None = None
    timeout: int = 60


@dataclass
class AppConfig:
    llm: LLMConfig
    github: GitHubConfig
    http: HttpConfig
    fast_llm: LLMConfig | None = None
    defuddle: DefuddleConfig = field(default_factory=DefuddleConfig)
    opencli: OpenCLIConfig = field(default_factory=OpenCLIConfig)


def _require(mapping: dict[str, Any], key: str) -> Any:
    if key not in mapping or mapping[key] in ("", None):
        raise ValueError(f"配置缺少必填字段: {key}")
    return mapping[key]


def _build_llm_config(llm_raw: dict[str, Any]) -> LLMConfig:
    provider = (llm_raw.get("provider") or "openai").lower()
    api_key = _require(llm_raw, "api_key")
    model = _require(llm_raw, "model")
    base_url = llm_raw.get("base_url")

    if provider in ("openai", "openai-response"):
        base_url = base_url or "https://api.openai.com"

    enable_thinking = llm_raw.get("enable_thinking", True)
    max_input_tokens = llm_raw.get("max_input_tokens", 10000)

    return LLMConfig(
        provider=provider,
        api_key=api_key,
        model=model,
        base_url=base_url,
        enable_thinking=bool(enable_thinking),
        max_input_tokens=int(max_input_tokens),
    )


def load_config(path: str | Path) -> AppConfig:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"配置文件不存在: {path}")

    with path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    llm_raw = raw.get("llm", {})
    llm_fast_raw = raw.get("llm_fast")
    github_raw = raw.get("github", {})
    defuddle_raw = raw.get("defuddle", {}) or {}
    http_raw = raw.get("http", {}) or {}
    opencli_raw = raw.get("opencli", {}) or {}

    llm = _build_llm_config(llm_raw)
    fast_llm = _build_llm_config(llm_fast_raw) if llm_fast_raw else None

    github = GitHubConfig(
        repo=_require(github_raw, "repo"),
        branch=github_raw.get("branch", "main"),
        target_dir=github_raw.get("target_dir", "").rstrip("/"),
        pat=str(github_raw.get("pat") or ""),
    )

    http = HttpConfig(
        verify_ssl=http_raw.get("verify_ssl", True),
    )

    defuddle = DefuddleConfig(
        enabled=bool(defuddle_raw.get("enabled", True)),
        base_url=defuddle_raw.get("base_url"),
        strip_tracking=bool(defuddle_raw.get("strip_tracking", True)),
    )

    window = str(opencli_raw.get("window") or "background").strip().lower()
    if window not in {"background", "foreground"}:
        raise ValueError("配置非法: opencli.window 必须是 background 或 foreground")
    opencli_timeout = int(opencli_raw.get("timeout", 60))
    if opencli_timeout <= 0:
        raise ValueError("配置非法: opencli.timeout 必须 > 0")

    opencli = OpenCLIConfig(
        binary=str(opencli_raw.get("binary") or "opencli"),
        window=window,
        cdp_endpoint=opencli_raw.get("cdp_endpoint"),
        timeout=opencli_timeout,
    )

    return AppConfig(
        llm=llm,
        github=github,
        http=http,
        fast_llm=fast_llm,
        defuddle=defuddle,
        opencli=opencli,
    )
