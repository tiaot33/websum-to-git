from __future__ import annotations

import json
from pathlib import Path

from websum_to_git.cli import main
from websum_to_git.config import AppConfig, DefuddleConfig, GitHubConfig, HttpConfig, LLMConfig
from websum_to_git.fetchers.structs import PageContent
from websum_to_git.pipeline import PipelineResult


def _config() -> AppConfig:
    return AppConfig(
        llm=LLMConfig(provider="openai", api_key="key", model="model"),
        github=GitHubConfig(repo="owner/repo"),
        http=HttpConfig(),
        defuddle=DefuddleConfig(enabled=False),
    )


def test_cli_fetch_writes_json(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "llm:\n  provider: openai\n  api_key: k\n  model: m\ngithub:\n  repo: owner/repo\n",
        encoding="utf-8",
    )
    page = PageContent(
        url="https://example.com",
        final_url="https://example.com",
        title="T",
        text="body",
        markdown="body",
        raw_html="",
        article_html="",
    )
    monkeypatch.setattr("websum_to_git.cli.load_config", lambda path: _config())
    monkeypatch.setattr("websum_to_git.cli.fetch_page", lambda url, config: page)
    out = tmp_path / "page.json"

    assert main(["--config", str(config_path), "fetch", "https://example.com", "-o", str(out)]) == 0

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["title"] == "T"
    assert payload["markdown"] == "body"


def test_cli_publish_prints_github_url(tmp_path: Path, monkeypatch, capsys) -> None:
    note = tmp_path / "note.md"
    note.write_text("# title\n", encoding="utf-8")

    class FakePipeline:
        def __init__(self, config) -> None:
            pass

        def publish_markdown(self, *, content: str, source: str, title: str) -> PipelineResult:
            assert content == "# title\n"
            return PipelineResult(
                file_path="notes/x.md",
                commit_hash="abc",
                github_url="https://github.com/owner/repo/blob/main/notes/x.md",
            )

    monkeypatch.setattr("websum_to_git.cli.load_config", lambda path: _config())
    monkeypatch.setattr("websum_to_git.cli.HtmlToObsidianPipeline", FakePipeline)

    assert main(["publish", str(note), "--title", "title", "--source", "https://example.com"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["github_url"].endswith("notes/x.md")
    assert payload["commit_hash"] == "abc"
