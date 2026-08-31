"""使用 OpenCLI 连接用户浏览器进行网页截图。"""

from __future__ import annotations

import logging
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING

from .opencli_helper import OpenCLIClient, OpenCLIPage
from .structs import FetchError

if TYPE_CHECKING:
    from websum_to_git.config import AppConfig, OpenCLIConfig

logger = logging.getLogger(__name__)


def capture_screenshot(
    url: str,
    timeout: int = 15,
    full_page: bool = True,  # noqa: ARG001
    *,
    config: AppConfig | None = None,
) -> bytes:
    """通过 OpenCLI 对目标网页截图并返回 PNG 字节。

    OpenCLI 当前输出视口截图；full_page 仅为兼容旧调用签名。
    """

    opencli = _resolve_opencli_config(config)
    tmp_dir = Path(tempfile.gettempdir())
    screenshot_path = tmp_dir / f"websum_url2img_{int(time.time() * 1000)}.png"
    client = OpenCLIClient(
        binary=opencli.binary,
        window=opencli.window,
        cdp_endpoint=opencli.cdp_endpoint,
        command_timeout=max(timeout, opencli.timeout, 15),
    )
    page = OpenCLIPage(client)

    try:
        logger.info("OpenCLI 截图导航: %s (session=%s)", url, client.session)
        page.goto(url, timeout=timeout)
        try:
            page.wait_for_load_state("load", timeout=8000)
        except FetchError:
            logger.debug("截图等待 load 失败，继续截图")
        page.wait_for_timeout(1500)
        page.screenshot(path=str(screenshot_path), full_page=full_page)
        data = screenshot_path.read_bytes()
        if not data:
            raise FetchError(f"OpenCLI 截图为空: {url}")
        logger.info("OpenCLI 截图完成: %s", url)
        return data
    except FetchError:
        raise
    except FileNotFoundError as exc:
        # 部分环境下 screenshot 只把 base64 打到 stdout
        payload = page.screenshot(path=None)
        if payload:
            return payload
        raise FetchError(f"OpenCLI 截图失败: {url}") from exc
    except Exception as exc:
        raise FetchError(f"OpenCLI 截图失败: {url}") from exc
    finally:
        page.close()
        screenshot_path.unlink(missing_ok=True)


def _resolve_opencli_config(config: AppConfig | None) -> OpenCLIConfig:
    if config is not None:
        return config.opencli
    from websum_to_git.config import OpenCLIConfig

    return OpenCLIConfig()
