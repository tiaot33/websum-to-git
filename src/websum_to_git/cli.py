"""WebSum CLI：抓取网页、AI 总结、通过 gh 发布到 GitHub。"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .config import load_config
from .fetchers import fetch_page
from .pipeline import HtmlToObsidianPipeline


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    )


def cmd_fetch(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    page = fetch_page(args.url, config)
    payload = {
        "url": page.url,
        "final_url": page.final_url,
        "title": page.title,
        "text": page.text,
        "markdown": page.markdown,
        "extra_meta": page.extra_meta,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(args.output)
    else:
        print(text)
    return 0


def cmd_summarize(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    pipeline = HtmlToObsidianPipeline(config)
    markdown, title = pipeline.build_note_markdown(args.url)
    if args.output:
        Path(args.output).write_text(markdown, encoding="utf-8")
        print(args.output)
    else:
        print(markdown)
    if args.show_title:
        print(title, file=sys.stderr)
    return 0


def cmd_publish(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    pipeline = HtmlToObsidianPipeline(config)
    content = Path(args.file).read_text(encoding="utf-8")
    title = args.title or Path(args.file).stem
    source = args.source or title
    result = pipeline.publish_markdown(content=content, source=source, title=title)
    print(json.dumps(
        {
            "file_path": result.file_path,
            "commit_hash": result.commit_hash,
            "github_url": result.github_url,
        },
        ensure_ascii=False,
        indent=2,
    ))
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    pipeline = HtmlToObsidianPipeline(config)
    result = pipeline.process_url(args.url)
    print(json.dumps(
        {
            "file_path": result.file_path,
            "commit_hash": result.commit_hash,
            "github_url": result.github_url,
            "summarized": result.summarized,
        },
        ensure_ascii=False,
        indent=2,
    ))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="抓取网页 → AI 总结 → 用 gh 提交到 GitHub")
    parser.add_argument("--config", default="config.yaml", help="配置文件路径（默认: config.yaml）")
    parser.add_argument("-v", "--verbose", action="store_true", help="输出调试日志")
    sub = parser.add_subparsers(dest="command", required=True)

    fetch = sub.add_parser("fetch", help="只抓取网页，输出 JSON")
    fetch.add_argument("url", help="目标 URL")
    fetch.add_argument("-o", "--output", help="写入 JSON 文件；默认打印到 stdout")
    fetch.set_defaults(func=cmd_fetch)

    summarize = sub.add_parser("summarize", help="抓取并生成 Markdown 笔记（不发布）")
    summarize.add_argument("url", help="目标 URL")
    summarize.add_argument("-o", "--output", help="写入 Markdown 文件；默认打印到 stdout")
    summarize.add_argument("--show-title", action="store_true", help="把标题打到 stderr")
    summarize.set_defaults(func=cmd_summarize)

    publish = sub.add_parser("publish", help="用 gh 把已有 Markdown 提交到 GitHub")
    publish.add_argument("file", help="本地 Markdown 文件")
    publish.add_argument("--title", help="文件名用的标题，默认取文件名")
    publish.add_argument("--source", help="commit 信息里的来源，默认与标题相同")
    publish.set_defaults(func=cmd_publish)

    run = sub.add_parser("run", help="抓取 + 总结 + gh 发布")
    run.add_argument("url", help="目标 URL")
    run.set_defaults(func=cmd_run)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _setup_logging(args.verbose)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
