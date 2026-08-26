#!/usr/bin/env bash
# Cloud Agent 安装脚本：幂等地准备 WebSum-To-Git 开发环境。
# 在 VM 启动/构建、拉取最新代码后运行，负责刷新系统依赖、Python 依赖与浏览器内核。
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  SUDO="sudo"
fi

echo "==> 1/4 安装系统依赖（Camoufox/Firefox 运行库 + Xvfb 虚拟显示）"
export DEBIAN_FRONTEND=noninteractive
${SUDO} apt-get update -qq
${SUDO} apt-get install -y --no-install-recommends \
  libgtk-3-0 libx11-xcb1 libasound2t64 \
  libgl1-mesa-dri libglu1-mesa mesa-utils libegl1 libgbm1 \
  libdbus-glib-1-2 libxt6t64 \
  libatk1.0-0t64 libatk-bridge2.0-0t64 libcups2t64 libdrm2 \
  libxkbcommon0 libpango-1.0-0 libcairo2 libxcomposite1 libxdamage1 \
  libxrandr2 libxfixes3 libnss3 libnspr4 libxcb1 libxrender1 \
  ca-certificates xvfb fonts-liberation
${SUDO} rm -rf /var/lib/apt/lists/*

echo "==> 2/4 安装 uv 到 /usr/local/bin（对所有 shell 可用）"
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh \
    | ${SUDO} env UV_INSTALL_DIR=/usr/local/bin UV_UNMANAGED_INSTALL=1 sh
fi

echo "==> 3/4 同步 Python 依赖（含 dev：ruff/pyright/pytest）"
# 锁文件已提交，使用 --frozen 保证可复现且不改写 uv.lock。
uv sync --frozen

echo "==> 4/4 下载并激活 Camoufox 浏览器内核"
# cloverlabs-camoufox 需要 fontconfigs/<os> 目录布局，官方 bundle 暂缺该布局，
# 仅 CoryKing fork 提供，故固定使用该版本以保证无头抓取/截图可用。
CAMOUFOX_VERSION="coryking/stable/142.0.1-fork.26"
printf 'y\n' | uv run python -m camoufox fetch "${CAMOUFOX_VERSION}"
uv run python -m camoufox set "${CAMOUFOX_VERSION}"

echo "==> install.sh 完成：$(uv run python -m camoufox active 2>/dev/null | tail -1)"
