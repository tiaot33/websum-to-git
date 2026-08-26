#!/usr/bin/env bash
# Cloud Agent 启动脚本：每次开机运行，幂等地拉起 Xvfb 虚拟显示 :99。
# Camoufox(Firefox) 默认以有头模式运行，需要一个可用的 X 显示；
# 抓取/截图或运行 Bot 时使用 `DISPLAY=:99 ...` 或 `xvfb-run -a ...`。
set -euo pipefail

DISPLAY_NUM=99

if [ -e "/tmp/.X11-unix/X${DISPLAY_NUM}" ]; then
  echo "Xvfb :${DISPLAY_NUM} 已在运行"
  exit 0
fi

# 清理可能残留的锁文件，避免 "server already active" 报错
rm -f "/tmp/.X${DISPLAY_NUM}-lock" 2>/dev/null || true

Xvfb ":${DISPLAY_NUM}" -screen 0 1920x1080x24 >/tmp/xvfb.log 2>&1 &

# 等待显示套接字就绪
for _ in $(seq 1 20); do
  if [ -e "/tmp/.X11-unix/X${DISPLAY_NUM}" ]; then
    echo "Xvfb :${DISPLAY_NUM} 已就绪（使用 DISPLAY=:${DISPLAY_NUM} 或 xvfb-run 运行浏览器任务）"
    exit 0
  fi
  sleep 0.5
done

echo "警告：Xvfb :${DISPLAY_NUM} 启动超时，请检查 /tmp/xvfb.log" >&2
exit 1
