"""浏览器通用 Fetcher。

通过 OpenCLI 连接用户已登录的 Chrome，抓取需要 JavaScript 渲染的网页。
作为默认的后备 Fetcher，处理所有不被其他专用 Fetcher 匹配的 URL。
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from .headless_strategies.registry import get_route
from .html_utils import extract_article
from .opencli_helper import fetch_with_opencli, remove_overlays
from .structs import PageContent, get_common_config

if TYPE_CHECKING:
    from websum_to_git.config import AppConfig

logger = logging.getLogger(__name__)


def fetch_headless(url: str, config: AppConfig) -> PageContent:
    """浏览器抓取器，使用 OpenCLI 和策略注册表。"""

    route = get_route(url)

    base_timeout, _ = get_common_config(config)
    timeout = base_timeout
    scroll = True
    wait_selector = None
    post_process = remove_overlays
    extract = None

    if route:
        logger.info("Headless Strategy 命中: %s (策略: %s)", url, route.name)
        cfg = route.config
        if cfg.timeout:
            timeout = cfg.timeout
        if cfg.wait_selector:
            wait_selector = cfg.wait_selector
        scroll = cfg.scroll

        if route.process_page:
            post_process = route.process_page

        extract = route.extract

    logger.info("使用 OpenCLI Fetcher 抓取: %s (timeout=%d)", url, timeout)

    html, final_url, data = fetch_with_opencli(
        url,
        timeout=max(timeout, config.opencli.timeout),
        wait_selector=wait_selector,
        scroll=scroll,
        post_process=post_process,
        extract=extract,
        binary=config.opencli.binary,
        window=config.opencli.window,
        cdp_endpoint=config.opencli.cdp_endpoint,
    )

    if route and route.build_content:
        logger.debug("使用策略自定义构建内容")
        return route.build_content(url, final_url, html, data)

    article_data = extract_article(html, final_url)

    return PageContent(
        url=url,
        final_url=final_url,
        title=article_data.title,
        text=article_data.text,
        markdown=article_data.markdown,
        raw_html=html,
        article_html=article_data.article_html,
    )
