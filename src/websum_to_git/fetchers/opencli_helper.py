"""通过 OpenCLI 连接用户 Chrome，供抓取与截图复用。"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import time
import uuid
from collections.abc import Callable
from typing import Any, TypeVar
from urllib.parse import urljoin

from .structs import FetchError

logger = logging.getLogger(__name__)

T = TypeVar("T")
CommandRunner = Callable[[list[str], dict[str, str], int], str]

_MISSING = object()

COOKIE_CLICK_TARGETS = (
    "#onetrust-accept-btn-handler",
    "button#onetrust-accept-btn-handler",
    ".fc-cta-consent",
)


def _describe_runtime_error(exc: Exception) -> str:
    detail = str(exc).strip()
    if detail:
        return detail
    cause = exc.__cause__
    if cause:
        cause_text = str(cause).strip()
        if cause_text:
            return cause_text
    return exc.__class__.__name__


def _parse_cli_output(stdout: str) -> Any:
    """解析 OpenCLI 输出：优先 JSON envelope，否则返回原文。"""

    text = stdout.strip()
    if not text:
        return ""

    candidates: list[str] = [text]
    # 有些命令会在 JSON 前后打印日志，尝试提取最后一个 JSON 块
    for start_char, end_char in (("{", "}"), ("[", "]")):
        start = text.find(start_char)
        end = text.rfind(end_char)
        if start != -1 and end > start:
            candidates.append(text[start : end + 1])

    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and isinstance(data.get("error"), dict):
            error = data["error"]
            message = error.get("message") or error.get("code") or candidate
            raise FetchError(str(message))
        return data

    return text


def wrap_evaluate_script(script: str, arg: Any = _MISSING) -> str:
    """把 Playwright 风格的 evaluate(script, arg) 转成 OpenCLI eval 表达式。"""

    script = script.strip()
    if arg is _MISSING:
        return (
            "(async () => { "
            f"const __fn = ({script}); "
            "const __out = typeof __fn === 'function' ? __fn() : __fn; "
            "return await __out; })()"
        )

    arg_json = json.dumps(arg, ensure_ascii=False)
    return (
        "(async () => { "
        f"const __fn = ({script}); "
        f"const __out = typeof __fn === 'function' ? __fn({arg_json}) : __fn; "
        "return await __out; })()"
    )


def _default_runner(cmd: list[str], env: dict[str, str], timeout: int) -> str:
    try:
        completed = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=max(timeout, 1),
            env=env,
        )
    except FileNotFoundError as exc:
        raise FetchError(
            "未找到 opencli 可执行文件，请先安装：`npm install -g @jackwener/opencli`"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise FetchError(f"OpenCLI 命令超时: {' '.join(cmd[1:6])}") from exc

    stdout = completed.stdout or ""
    stderr = (completed.stderr or "").strip()
    if completed.returncode != 0:
        detail = stderr or stdout.strip() or f"exit={completed.returncode}"
        try:
            parsed = _parse_cli_output(stdout or stderr)
            if isinstance(parsed, dict) and parsed.get("error"):
                raise FetchError(str(parsed["error"]))
        except FetchError:
            raise
        except Exception:
            pass
        raise FetchError(f"OpenCLI 命令失败: {detail}")

    if stderr:
        logger.debug("OpenCLI stderr: %s", stderr)
    return stdout


class OpenCLIClient:
    """封装 `opencli browser <session> ...` 调用。"""

    def __init__(
        self,
        *,
        binary: str = "opencli",
        session: str | None = None,
        window: str = "background",
        cdp_endpoint: str | None = None,
        command_timeout: int = 60,
        runner: CommandRunner | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> None:
        self.binary = binary
        self.session = session or f"websum-{uuid.uuid4().hex[:10]}"
        self.window = window
        self.cdp_endpoint = cdp_endpoint
        self.command_timeout = command_timeout
        self._runner = runner or _default_runner
        self._extra_env = extra_env or {}

    def _env(self) -> dict[str, str]:
        env = os.environ.copy()
        env.update(self._extra_env)
        env["OPENCLI_WINDOW"] = self.window
        if self.cdp_endpoint:
            env["OPENCLI_CDP_ENDPOINT"] = self.cdp_endpoint
        return env

    def run(self, *args: str, timeout: int | None = None) -> Any:
        cmd = [self.binary, "browser", self.session, *args]
        logger.debug("OpenCLI: %s", " ".join(cmd))
        raw = self._runner(cmd, self._env(), timeout or self.command_timeout)
        return _parse_cli_output(raw)

    def open(self, url: str, *, timeout: int | None = None) -> Any:
        return self.run("open", url, "--window", self.window, timeout=timeout)

    def close(self) -> None:
        try:
            self.run("close")
        except FetchError as exc:
            logger.debug("关闭 OpenCLI session 失败（忽略）: %s", exc)


class OpenCLIElement:
    """用 CSS 选择器定位的轻量元素句柄。"""

    def __init__(self, page: OpenCLIPage, selector: str) -> None:
        self._page = page
        self._selector = selector

    def get_attribute(self, name: str) -> str | None:
        value = self._page.evaluate(
            """({ selector, name }) => {
                const el = document.querySelector(selector);
                return el ? el.getAttribute(name) : null;
            }""",
            {"selector": self._selector, "name": name},
        )
        return None if value in (None, "") else str(value)


class OpenCLIFrame:
    """OpenCLI iframe / 主文档执行上下文。"""

    def __init__(self, client: OpenCLIClient, index: int | None, url: str = "") -> None:
        self._client = client
        self.index = index
        self.url = url

    def evaluate(self, script: str, arg: Any = _MISSING) -> Any:
        expression = wrap_evaluate_script(script, arg)
        args = ["eval", expression]
        if self.index is not None:
            args.extend(["--frame", str(self.index)])
        return self._client.run(*args)


class OpenCLIPage:
    """对策略暴露的 Page 适配器，覆盖现有 Playwright 子集。"""

    def __init__(self, client: OpenCLIClient) -> None:
        self._client = client
        self._closed = False

    @property
    def url(self) -> str:
        result = self._client.run("get", "url")
        if isinstance(result, dict):
            return str(result.get("url") or result.get("value") or "")
        return str(result).strip()

    def goto(self, url: str, wait_until: str = "domcontentloaded", timeout: int | float | None = None) -> None:  # noqa: ARG002
        timeout_s = int(timeout / 1000) if timeout and timeout > 100 else int(timeout or self._client.command_timeout)
        self._client.open(url, timeout=max(timeout_s, 1))

    def evaluate(self, script: str, arg: Any = _MISSING) -> Any:
        return OpenCLIFrame(self._client, None, self.url).evaluate(script, arg)

    def wait_for_selector(self, selector: str, timeout: int = 10000) -> None:
        self._client.run("wait", "selector", selector, "--timeout", str(int(timeout)))

    def wait_for_timeout(self, timeout_ms: int) -> None:
        seconds = max(timeout_ms / 1000, 0.05)
        try:
            self._client.run("wait", "time", str(seconds))
        except FetchError:
            time.sleep(seconds)

    def wait_for_load_state(self, state: str = "load", timeout: int = 8000) -> None:  # noqa: ARG002
        # OpenCLI 没有对等的 load/networkidle；用短等待近似。
        self.wait_for_timeout(min(int(timeout), 2000))

    def content(self) -> str:
        result = self._client.run("get", "html")
        if isinstance(result, dict):
            html = result.get("html") or result.get("content") or result.get("value")
            if html is None:
                return json.dumps(result, ensure_ascii=False)
            return str(html)
        return str(result)

    def query_selector(self, selector: str) -> OpenCLIElement | None:
        exists = self.evaluate(
            """(selector) => Boolean(document.querySelector(selector))""",
            selector,
        )
        if not exists:
            return None
        return OpenCLIElement(self, selector)

    @property
    def frames(self) -> list[OpenCLIFrame]:
        listed: list[OpenCLIFrame] = [OpenCLIFrame(self._client, None, self.url)]
        try:
            raw = self._client.run("frames")
        except FetchError as exc:
            logger.debug("列出 iframe 失败，仅使用主文档: %s", exc)
            return listed

        items: list[Any]
        if isinstance(raw, list):
            items = raw
        elif isinstance(raw, dict):
            maybe = raw.get("frames") or raw.get("value") or []
            items = maybe if isinstance(maybe, list) else []
        else:
            items = []

        for item in items:
            if not isinstance(item, dict):
                continue
            index = item.get("index")
            if index is None:
                continue
            listed.append(OpenCLIFrame(self._client, int(index), str(item.get("url") or "")))
        return listed

    def screenshot(self, path: str | None = None, full_page: bool = True) -> bytes | None:  # noqa: ARG002
        args = ["screenshot"]
        if path:
            args.append(path)
        result = self._client.run(*args)
        if path:
            return None
        if isinstance(result, dict):
            payload = result.get("png") or result.get("data") or result.get("value")
            if isinstance(payload, str):
                import base64

                return base64.b64decode(payload)
            return None
        if isinstance(result, str) and result:
            import base64

            return base64.b64decode(result)
        return None

    def click(self, selector: str, timeout: int = 2000) -> None:  # noqa: ARG002
        self._client.run("click", selector)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._client.close()


def get_opencli_status(binary: str = "opencli") -> str:
    """返回 OpenCLI 版本或安装状态，供 /status 展示。"""

    resolved = shutil.which(binary) or binary
    try:
        completed = subprocess.run(
            [resolved, "--version"],
            check=False,
            capture_output=True,
            text=True,
            timeout=8,
        )
    except FileNotFoundError:
        return "未安装"
    except Exception as exc:  # pragma: no cover - 环境异常
        logger.warning("读取 OpenCLI 版本失败: %s", exc)
        return "未知"

    if completed.returncode != 0:
        return "未安装"

    version = (completed.stdout or completed.stderr or "").strip().splitlines()
    return version[0] if version else "已安装"


def _auto_scroll(page: OpenCLIPage, max_iterations: int = 8) -> None:
    """用 OpenCLI scroll 触发懒加载，避免依赖只读 eval。"""

    try:
        for _ in range(max_iterations):
            page._client.run("scroll", "down", "--amount", "800")
            page.wait_for_timeout(350)
    except FetchError as exc:
        logger.warning("页面滚动执行出错 (非致命): %s", exc)


def fetch_with_opencli(
    url: str,
    *,
    timeout: int,
    wait_selector: str | None = None,
    scroll: bool = True,
    post_process: Callable[[OpenCLIPage], None] | None = None,
    extract: Callable[[OpenCLIPage], Any] | None = None,
    binary: str = "opencli",
    window: str = "background",
    cdp_endpoint: str | None = None,
    extra_env: dict[str, str] | None = None,
    runner: CommandRunner | None = None,
) -> tuple[str, str, Any | None]:
    """通过 OpenCLI 打开用户浏览器中的页面并返回 HTML/最终 URL/自定义数据。"""

    client = OpenCLIClient(
        binary=binary,
        window=window,
        cdp_endpoint=cdp_endpoint,
        command_timeout=max(timeout, 15),
        runner=runner,
        extra_env=extra_env,
    )
    page = OpenCLIPage(client)

    try:
        logger.info("OpenCLI 导航: %s (session=%s)", url, client.session)
        page.goto(url, timeout=timeout)

        try:
            page.wait_for_load_state("load", timeout=8000)
        except FetchError:
            logger.debug("等待 load 状态失败，继续抓取")

        if wait_selector:
            try:
                page.wait_for_selector(wait_selector, timeout=15000)
            except FetchError:
                logger.debug("等待选择器超时，继续抓取: %s", wait_selector)

        if post_process:
            post_process(page)

        if scroll:
            _auto_scroll(page)
            page.wait_for_timeout(1500)

        data = extract(page) if extract else None
        html = page.content()
        final_url = page.url or url
        if final_url.startswith("/"):
            final_url = urljoin(url, final_url)
        logger.info("OpenCLI 抓取完成, 最终 URL: %s, HTML 长度: %d", final_url, len(html))
        return html, final_url, data
    except FetchError:
        raise
    except Exception as exc:
        raise FetchError(f"OpenCLI 抓取失败: {url} ({_describe_runtime_error(exc)})") from exc
    finally:
        page.close()


def remove_overlays(page: OpenCLIPage) -> None:
    """移除常见 Cookie/弹窗遮挡。点击走 OpenCLI click，删除走 eval。"""

    logger.info("尝试移除页面悬浮窗和干扰元素")

    for selector in COOKIE_CLICK_TARGETS:
        try:
            page.click(selector)
            page.wait_for_timeout(400)
        except FetchError:
            continue

    try:
        page.evaluate(
            """() => {
                const keywords = [
                    "accept", "accept all", "accept cookies", "agree", "i agree", "allow", "allow all", "consent",
                    "接受", "同意", "允许", "全部接受", "此时接受", "知道了", "ok", "got it"
                ];
                const candidates = Array.from(document.querySelectorAll(
                    'button, a, div[role="button"], input[type="button"], input[type="submit"]'
                ));
                for (const el of candidates) {
                    if (el.offsetParent === null) continue;
                    const text = (el.innerText || el.textContent || "").trim().toLowerCase();
                    if (keywords.some(k => text === k || text === k + "!" || text === k + ".")) {
                        el.click();
                        return true;
                    }
                }
                return false;
            }"""
        )
        page.wait_for_timeout(800)
    except FetchError as exc:
        logger.debug("通过 eval 点击 Cookie 按钮失败（OpenCLI eval 可能只读）: %s", exc)

    selectors = [
        "#onetrust-banner-sdk",
        ".fc-consent-root",
        "#cookie-banner",
        ".cookie-banner",
        "#cookies-banner",
        ".cookies-banner",
        "[id*='cookie-consent']",
        "[class*='cookie-consent']",
        "[id*='cookie-notice']",
        "[class*='cookie-notice']",
        ".cc-banner",
        ".cc-window",
        ".adsbygoogle",
        ".ad-container",
        "div[class*='popup'][style*='fixed']",
        "div[class*='modal'][style*='fixed']",
    ]
    try:
        page.evaluate(
            """(selectors) => {
                selectors.forEach(selector => {
                    try {
                        document.querySelectorAll(selector).forEach(el => {
                            if ((el.innerText || "").length < 2000) {
                                el.remove();
                            }
                        });
                    } catch (e) {}
                });
            }""",
            selectors,
        )
    except FetchError as exc:
        logger.warning("移除悬浮窗时发生错误: %s", exc)
