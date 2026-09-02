#!/usr/bin/env python3
"""用 gh 把 Markdown 笔记发布到 / 从 GitHub 仓库删除。

用法:
    note_gh.py publish --file /tmp/websum/note.md --title "AI 标题" --source "https://..." \
        [--repo owner/repo] [--branch main] [--dir notes]
    note_gh.py delete --path notes/20251210-010000-xxx.md [--repo owner/repo] [--branch main]
    note_gh.py filename --title "AI 标题"        # 只打印将要生成的文件名，不做网络请求

--repo / --branch / --dir 缺省时依次读环境变量 WEBSUM_GH_REPO / WEBSUM_GH_BRANCH / WEBSUM_GH_DIR，
branch 默认 main，dir 默认为空（仓库根目录）。

输出: 一行 JSON。publish -> {"path","commit","html_url"}；delete -> {"path","commit"}。
退出码: 0 成功；1 参数缺失；其余为 gh 的退出码。
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def safe_filename(title: str, now: datetime) -> str:
    safe_title = "".join(c if c.isalnum() or c in "-_" else "-" for c in title)[:60] or "note"
    return f"{now.strftime('%Y%m%d-%H%M%S')}-{safe_title}.md"


def gh_api(args: list[str], payload: dict | None = None) -> dict:
    cmd = ["gh", "api", *args]
    stdin = None
    if payload is not None:
        cmd += ["--input", "-"]
        stdin = json.dumps(payload)
    proc = subprocess.run(cmd, input=stdin, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.exit(proc.returncode)
    return json.loads(proc.stdout) if proc.stdout.strip() else {}


def resolve(value: str | None, env: str, default: str | None = None, *, required: bool = False) -> str:
    result = value or os.environ.get(env) or default
    if required and not result:
        sys.stderr.write(f"缺少参数：请传入对应选项或设置环境变量 {env}\n")
        sys.exit(1)
    return result or ""


def cmd_publish(a: argparse.Namespace) -> None:
    repo = resolve(a.repo, "WEBSUM_GH_REPO", required=True)
    branch = resolve(a.branch, "WEBSUM_GH_BRANCH", "main")
    target_dir = resolve(a.dir, "WEBSUM_GH_DIR").strip("/")

    now = datetime.now()
    filename = safe_filename(a.title, now)
    path = f"{target_dir}/{filename}" if target_dir else filename
    content = Path(a.file).read_bytes()

    result = gh_api(
        ["-X", "PUT", f"repos/{repo}/contents/{path}"],
        {
            "message": f"Add note from {a.source} at {now.strftime('%Y%m%d-%H%M%S')}",
            "content": base64.b64encode(content).decode("ascii"),
            "branch": branch,
        },
    )
    commit = (result.get("commit") or {}).get("sha")
    html_url = (result.get("content") or {}).get("html_url") or f"https://github.com/{repo}/blob/{branch}/{path}"
    print(json.dumps({"path": path, "commit": commit, "html_url": html_url}, ensure_ascii=False))


def cmd_delete(a: argparse.Namespace) -> None:
    repo = resolve(a.repo, "WEBSUM_GH_REPO", required=True)
    branch = resolve(a.branch, "WEBSUM_GH_BRANCH", "main")
    path = a.path.lstrip("/")

    meta = gh_api([f"repos/{repo}/contents/{path}?ref={branch}"])
    if isinstance(meta, list):
        sys.stderr.write(f"路径指向目录而非文件: {path}\n")
        sys.exit(1)

    result = gh_api(
        ["-X", "DELETE", f"repos/{repo}/contents/{path}"],
        {"message": f"Delete {path} via websum skill", "sha": meta["sha"], "branch": branch},
    )
    commit = (result.get("commit") or {}).get("sha")
    print(json.dumps({"path": path, "commit": commit}, ensure_ascii=False))


def cmd_filename(a: argparse.Namespace) -> None:
    print(safe_filename(a.title, datetime.now()))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repo", help="owner/repo，默认 $WEBSUM_GH_REPO")
    common.add_argument("--branch", help="默认 $WEBSUM_GH_BRANCH 或 main")

    p = sub.add_parser("publish", parents=[common])
    p.add_argument("--file", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--dir", help="目标目录，默认 $WEBSUM_GH_DIR 或仓库根目录")
    p.set_defaults(func=cmd_publish)

    d = sub.add_parser("delete", parents=[common])
    d.add_argument("--path", required=True)
    d.set_defaults(func=cmd_delete)

    f = sub.add_parser("filename")
    f.add_argument("--title", required=True)
    f.set_defaults(func=cmd_filename)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
