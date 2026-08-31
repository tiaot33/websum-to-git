"""通过 `gh api` 把笔记提交到 GitHub。"""

from __future__ import annotations

import base64
import json
import logging
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote

from .config import GitHubConfig

logger = logging.getLogger(__name__)

GhRunner = Callable[..., str]


@dataclass
class PublishResult:
    file_path: str
    commit_hash: str | None
    web_url: str | None


def _default_gh_runner(args: list[str], *, input_text: str | None = None, timeout: int = 60) -> str:
    if not shutil.which(args[0] if args and args[0] != "gh" else "gh") and args[0] == "gh":
        raise RuntimeError("未找到 gh 可执行文件，请先安装 GitHub CLI 并执行 `gh auth login`")
    try:
        completed = subprocess.run(
            args,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            input=input_text,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("未找到 gh 可执行文件，请先安装 GitHub CLI 并执行 `gh auth login`") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"gh 命令超时: {' '.join(args[:6])}") from exc

    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip() or f"exit={completed.returncode}"
        raise RuntimeError(f"gh 命令失败: {detail}")
    return completed.stdout or ""


def build_note_path(target_dir: str, title: str, now: datetime | None = None) -> str:
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    safe_title = "".join(c if c.isalnum() or c in "-_" else "-" for c in title)[:60] or "note"
    filename = f"{stamp}-{safe_title}.md"
    if target_dir:
        return f"{target_dir.rstrip('/')}/{filename}"
    return filename


class GhPublisher:
    """用 `gh api` 创建/删除仓库文件，不依赖 PAT / PyGithub。"""

    def __init__(self, config: GitHubConfig, runner=None) -> None:
        if not config.repo or "/" not in config.repo:
            raise ValueError("GitHub repo 必须是 owner/repo 形式")
        self._config = config
        self._run = runner or _default_gh_runner

    def _api(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        encoded_path = quote(path, safe="/")
        endpoint = f"repos/{self._config.repo}/contents/{encoded_path}"
        args = ["gh", "api", "-X", method, endpoint, "-H", "Accept: application/vnd.github+json"]
        input_text = None
        if payload is not None:
            args.extend(["--input", "-"])
            input_text = json.dumps(payload, ensure_ascii=False)
        raw = self._run(args, input_text=input_text)
        raw = raw.strip()
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"raw": raw}

    def publish_markdown(self, *, content: str, source: str, title: str) -> PublishResult:
        logger.info("准备通过 gh 发布 Markdown, 仓库: %s, 分支: %s", self._config.repo, self._config.branch)
        path = build_note_path(self._config.target_dir, title)
        timestamp_str = datetime.now().strftime("%Y%m%d-%H%M%S")
        message = f"Add note from {source} at {timestamp_str}"
        payload = {
            "message": message,
            "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
            "branch": self._config.branch,
        }
        logger.info("目标文件路径: %s", path)
        result = self._api("PUT", path, payload)
        commit = result.get("commit") if isinstance(result, dict) else None
        commit_hash = commit.get("sha") if isinstance(commit, dict) else None
        content_obj = result.get("content") if isinstance(result, dict) else None
        web_url = None
        if isinstance(content_obj, dict):
            web_url = content_obj.get("html_url")
        if not web_url:
            web_url = f"https://github.com/{self._config.repo}/blob/{self._config.branch}/{path}"
        logger.info("GitHub 发布成功, commit: %s, url: %s", commit_hash, web_url)
        return PublishResult(file_path=path, commit_hash=commit_hash, web_url=web_url)

    def delete_file(self, file_path: str) -> str:
        logger.info("正在通过 gh 删除 GitHub 文件: %s", file_path)
        existing = self._api("GET", file_path)
        sha = existing.get("sha") if isinstance(existing, dict) else None
        if not sha:
            raise RuntimeError(f"无法删除文件 {file_path}: 找不到 sha")
        payload = {
            "message": f"Delete {file_path} via WebSum",
            "sha": sha,
            "branch": self._config.branch,
        }
        result = self._api("DELETE", file_path, payload)
        commit = result.get("commit") if isinstance(result, dict) else None
        commit_hash = commit.get("sha") if isinstance(commit, dict) else "unknown"
        logger.info("文件已删除: %s, commit: %s", file_path, commit_hash)
        return str(commit_hash)
