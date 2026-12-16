#!/usr/bin/env bash
# 在后台出图。适用于光盘离线安装和 README 里的联网安装。
set -eu
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
    echo '请先按 README.md 安装依赖。' >&2
    exit 1
fi
if [[ -d .venv/mesa ]]; then
    export LD_LIBRARY_PATH="$PWD/.venv/mesa/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
unset DISPLAY WAYLAND_DISPLAY
nohup .venv/bin/python -u 生成图片测试.py > render.log 2>&1 < /dev/null &
echo "后台进程 $! 已启动，日志位于 $PWD/render.log"
echo "用 cat \"$PWD/render.log\" 查看结果，末行以 OK 开头表示成功。"
