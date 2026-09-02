#!/usr/bin/env python3
"""通过 Defuddle 代理把网页抓成 Markdown。

用法:
    fetch_defuddle.py <url> [--min-chars 500] [--base-url https://defuddle.md] [--timeout 30]
    fetch_defuddle.py <url> --normalize-only     # 只打印去追踪参数后的 URL，不发请求

行为:
    1. 去掉 URL 中的追踪参数（utm_* / fbclid / gclid / spm / ...）；
       x.com / twitter.com 的 status 链接没有业务参数，query 整段丢弃（含 s= / t=）
    2. GET {base_url}/{url 去协议头}
    3. 正文（去 front matter 后）不足 --min-chars 时返回退出码 3

输出:
    stdout  Defuddle 返回的完整 Markdown（含 YAML front matter: title/source/author/site/published/...）
    stderr  诊断信息（归一化后的 URL、正文长度）

退出码:
    0 成功；2 请求失败或返回为空；3 正文过短（调用方应降级到 opencli）
"""

from __future__ import annotations

import argparse
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_QUERY_KEYS = frozenset(
    {
        "_ga", "_gl", "dclid", "fbclid", "gclid", "igshid", "mc_cid",
        "mc_eid", "mkt_tok", "msclkid", "si", "spm", "yclid", "s",
    }
)  # fmt: skip
_FRONT_MATTER_RE = re.compile(r"^---\s*\n.*?\n---\s*\n?", re.DOTALL)


QUERYLESS_HOSTS = frozenset({"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"})


def strip_tracking_params(url: str) -> str:
    parsed = urlsplit(url)
    if not parsed.query:
        return url
    if parsed.netloc.lower() in QUERYLESS_HOSTS:
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
    kept = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if not (k.lower().startswith("utm_") or k.lower() in TRACKING_QUERY_KEYS)
    ]
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(kept, doseq=True), parsed.fragment))


def build_proxy_url(url: str, base_url: str) -> str:
    stripped = url.split("://", 1)[1] if "://" in url else url
    return base_url.rstrip("/") + "/" + stripped


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url")
    parser.add_argument("--min-chars", type=int, default=500)
    parser.add_argument("--base-url", default="https://defuddle.md")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--normalize-only", action="store_true", help="只输出归一化 URL，不发请求")
    args = parser.parse_args()

    url = strip_tracking_params(args.url)
    if args.normalize_only:
        print(url)
        return 0

    proxy_url = build_proxy_url(url, args.base_url)
    print(f"[fetch_defuddle] url={url}", file=sys.stderr)

    # defuddle.md 对 Python-urllib 默认 UA 返回 403
    req = urllib.request.Request(
        proxy_url,
        headers={
            "Accept": "text/markdown, text/plain, */*",
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/128.0 Safari/537.36"
            ),
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            markdown = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"[fetch_defuddle] 请求失败: {exc}", file=sys.stderr)
        return 2

    if not markdown.strip():
        print("[fetch_defuddle] 返回内容为空", file=sys.stderr)
        return 2

    body = _FRONT_MATTER_RE.sub("", markdown, count=1).strip()
    print(f"[fetch_defuddle] 正文长度={len(body)} 阈值={args.min_chars}", file=sys.stderr)
    sys.stdout.write(markdown)
    if len(body) < args.min_chars:
        print("[fetch_defuddle] 正文过短，建议降级到 opencli", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
