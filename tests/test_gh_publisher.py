from __future__ import annotations

import base64
import json

import pytest

from websum_to_git.config import GitHubConfig
from websum_to_git.gh_publisher import GhPublisher, build_note_path


class ScriptedGh:
    def __init__(self, responses: list[object]) -> None:
        self.responses = responses
        self.calls: list[tuple[list[str], str | None]] = []

    def __call__(self, args: list[str], *, input_text: str | None = None, timeout: int = 60) -> str:
        self.calls.append((args, input_text))
        if not self.responses:
            raise AssertionError(f"多余的 gh 调用: {args}")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item if isinstance(item, str) else json.dumps(item)


def test_build_note_path_uses_target_dir() -> None:
    from datetime import datetime

    path = build_note_path("notes", "Hello World", now=datetime(2026, 8, 31, 12, 0, 0))
    assert path == "notes/20260831-120000-Hello-World.md"


def test_publish_markdown_uses_gh_api_put() -> None:
    runner = ScriptedGh(
        [
            {
                "commit": {"sha": "abc123"},
                "content": {"html_url": "https://github.com/owner/repo/blob/main/notes/x.md"},
            }
        ]
    )
    publisher = GhPublisher(GitHubConfig(repo="owner/repo", branch="main", target_dir="notes"), runner=runner)

    result = publisher.publish_markdown(content="# hi\n", source="https://example.com", title="Demo")

    assert result.commit_hash == "abc123"
    assert result.web_url.endswith(".md")
    assert result.file_path.startswith("notes/")
    args, input_text = runner.calls[0]
    assert args[:4] == ["gh", "api", "-X", "PUT"]
    assert "repos/owner/repo/contents/notes/" in args[4]
    payload = json.loads(input_text or "")
    assert payload["branch"] == "main"
    assert payload["message"].startswith("Add note from https://example.com")
    assert base64.b64decode(payload["content"]).decode() == "# hi\n"


def test_delete_file_gets_sha_then_deletes() -> None:
    runner = ScriptedGh(
        [
            {"sha": "file-sha"},
            {"commit": {"sha": "del-sha"}},
        ]
    )
    publisher = GhPublisher(GitHubConfig(repo="owner/repo"), runner=runner)

    commit = publisher.delete_file("notes/old.md")
    assert commit == "del-sha"
    assert runner.calls[0][0][3] == "GET"
    assert runner.calls[1][0][3] == "DELETE"
    delete_payload = json.loads(runner.calls[1][1] or "")
    assert delete_payload["sha"] == "file-sha"


def test_publish_requires_owner_repo() -> None:
    with pytest.raises(ValueError, match="owner/repo"):
        GhPublisher(GitHubConfig(repo="invalid"))
