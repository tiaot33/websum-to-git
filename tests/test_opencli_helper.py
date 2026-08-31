from __future__ import annotations

import json
from pathlib import Path

import pytest

from websum_to_git.config import (
    AppConfig,
    DefuddleConfig,
    GitHubConfig,
    HttpConfig,
    LLMConfig,
    OpenCLIConfig,
    TelegramConfig,
)
from websum_to_git.fetchers.headless import fetch_headless
from websum_to_git.fetchers.opencli_helper import (
    OpenCLIClient,
    OpenCLIPage,
    fetch_with_opencli,
    get_opencli_status,
    wrap_evaluate_script,
)
from websum_to_git.fetchers.screenshot import capture_screenshot
from websum_to_git.fetchers.structs import FetchError, PageContent


class ScriptedRunner:
    def __init__(self, responses: dict[tuple[str, ...], object]) -> None:
        self.responses = responses
        self.calls: list[list[str]] = []

    def __call__(self, cmd: list[str], env: dict[str, str], timeout: int) -> str:
        self.calls.append(cmd)
        key = tuple(cmd[3:])
        for prefix, value in self.responses.items():
            if key[: len(prefix)] == prefix:
                if isinstance(value, Exception):
                    raise value
                if callable(value):
                    return value(cmd, env, timeout)
                return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        raise AssertionError(f"未编排的 OpenCLI 命令: {cmd}")


def _build_config() -> AppConfig:
    return AppConfig(
        telegram=TelegramConfig(bot_token="token"),
        llm=LLMConfig(provider="openai", api_key="key", model="model"),
        github=GitHubConfig(repo="owner/repo", pat="pat"),
        http=HttpConfig(),
        defuddle=DefuddleConfig(enabled=False),
        opencli=OpenCLIConfig(binary="opencli", window="background"),
    )


def test_wrap_evaluate_script_invokes_function_with_arg() -> None:
    expr = wrap_evaluate_script("(selectors) => selectors.length", ["#a", "#b"])
    assert "selectors.length" in expr
    assert '["#a", "#b"]' in expr
    assert expr.startswith("(async () =>")


def test_opencli_page_evaluate_and_content() -> None:
    runner = ScriptedRunner(
        {
            ("eval",): {"title": "Hello"},
            ("get", "html"): "<html><body>ok</body></html>",
            ("get", "url"): "https://example.com/final",
            ("close",): "",
        }
    )
    page = OpenCLIPage(OpenCLIClient(runner=runner, session="websum-test"))

    assert page.evaluate("() => ({ title: document.title })") == {"title": "Hello"}
    assert page.content() == "<html><body>ok</body></html>"
    assert page.url == "https://example.com/final"
    page.close()
    assert any(call[3] == "close" for call in runner.calls)


def test_opencli_page_query_selector_and_frames() -> None:
    runner = ScriptedRunner(
        {
            ("eval",): True,
            ("get", "url"): "https://t.me/example",
            ("frames",): [{"index": 0, "url": "https://t.me/s/example?embed=1"}],
            ("close",): "",
        }
    )
    page = OpenCLIPage(OpenCLIClient(runner=runner, session="websum-test"))

    element = page.query_selector("iframe.space-iframe")
    assert element is not None
    frames = page.frames
    assert len(frames) == 2
    assert frames[1].url == "https://t.me/s/example?embed=1"
    assert frames[1].index == 0


def test_fetch_with_opencli_opens_waits_scrolls_and_closes() -> None:
    runner = ScriptedRunner(
        {
            ("open",): "target-1",
            ("wait",): "",
            ("scroll",): "",
            ("get", "html"): "<html><article>body</article></html>",
            ("get", "url"): "https://example.com/article",
            ("close",): "",
        }
    )

    html, final_url, data = fetch_with_opencli(
        "https://example.com/article",
        timeout=20,
        wait_selector="#content",
        scroll=True,
        runner=runner,
    )

    assert "body" in html
    assert final_url == "https://example.com/article"
    assert data is None
    opened = [call for call in runner.calls if call[3] == "open"]
    assert opened[0][4] == "https://example.com/article"
    assert "--window" in opened[0]
    assert any(call[3] == "scroll" for call in runner.calls)
    assert any(call[3:] == ["wait", "selector", "#content", "--timeout", "15000"] for call in runner.calls)
    assert any(call[3] == "close" for call in runner.calls)


def test_fetch_with_opencli_raises_fetch_error_on_cli_failure() -> None:
    def runner(cmd: list[str], env: dict[str, str], timeout: int) -> str:
        raise FetchError("未找到 opencli 可执行文件")

    with pytest.raises(FetchError, match="未找到 opencli"):
        fetch_with_opencli("https://example.com", timeout=10, runner=runner)


def test_fetch_headless_uses_opencli_and_readability(monkeypatch) -> None:
    def fake_fetch(url: str, **kwargs):
        assert url == "https://example.com/a"
        assert kwargs["binary"] == "opencli"
        assert kwargs["window"] == "background"
        return "<html><body><article><h1>标题</h1><p>正文内容足够长</p></article></body></html>", url, None

    monkeypatch.setattr("websum_to_git.fetchers.headless.fetch_with_opencli", fake_fetch)

    page = fetch_headless("https://example.com/a", _build_config())
    assert isinstance(page, PageContent)
    assert page.url == "https://example.com/a"
    assert page.raw_html.startswith("<html>")


def test_capture_screenshot_writes_png(tmp_path: Path, monkeypatch) -> None:
    png = b"\x89PNG\r\n\x1a\n" + b"fake"

    class FakePage:
        def __init__(self) -> None:
            self.closed = False

        def goto(self, url: str, timeout: int | None = None) -> None:
            assert url.startswith("https://")

        def wait_for_load_state(self, *args, **kwargs) -> None:
            return None

        def wait_for_timeout(self, timeout_ms: int) -> None:
            return None

        def screenshot(self, path: str | None = None, full_page: bool = True) -> bytes | None:
            if path:
                Path(path).write_bytes(png)
                return None
            return png

        def close(self) -> None:
            self.closed = True

    fake_page = FakePage()

    class FakeClient:
        session = "websum-test"

    monkeypatch.setattr("websum_to_git.fetchers.screenshot.OpenCLIClient", lambda **kwargs: FakeClient())
    monkeypatch.setattr("websum_to_git.fetchers.screenshot.OpenCLIPage", lambda client: fake_page)

    data = capture_screenshot("https://example.com", config=_build_config())
    assert data == png
    assert fake_page.closed is True


def test_get_opencli_status_returns_version(monkeypatch) -> None:
    class Result:
        returncode = 0
        stdout = "opencli 1.6.9\n"
        stderr = ""

    monkeypatch.setattr("websum_to_git.fetchers.opencli_helper.shutil.which", lambda binary: "/usr/bin/opencli")
    monkeypatch.setattr(
        "websum_to_git.fetchers.opencli_helper.subprocess.run",
        lambda *args, **kwargs: Result(),
    )
    assert get_opencli_status() == "opencli 1.6.9"


def test_get_opencli_status_returns_not_installed(monkeypatch) -> None:
    monkeypatch.setattr("websum_to_git.fetchers.opencli_helper.shutil.which", lambda binary: None)

    def boom(*args, **kwargs):
        raise FileNotFoundError("missing")

    monkeypatch.setattr("websum_to_git.fetchers.opencli_helper.subprocess.run", boom)
    assert get_opencli_status("opencli") == "未安装"
