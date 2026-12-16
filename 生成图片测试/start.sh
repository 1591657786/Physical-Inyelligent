#!/usr/bin/env bash
# 从配套的 VirtualBox 光盘安装到当前用户的家目录，全程无需 sudo。
set -eu
disc=$(cd "$(dirname "$0")" && pwd)
dest="$HOME/生成图片测试"
if [[ ! -f "$disc/repo.tgz" ]]; then
    echo '请从配套光盘运行 start.sh。只有源码时按 README.md 联网安装。' >&2
    exit 1
fi
if [[ "$(uname -m)" != x86_64 ]] || ! python3 -c 'import sys, venv; assert sys.version_info[:2] == (3, 12)'; then
    echo '离线包需要 Ubuntu 24.04 x86_64 和 Python 3.12。' >&2
    exit 1
fi
if [[ -e "$dest" || -L "$dest" ]]; then
    echo "已存在 $dest，停止安装以保留已有文件。已装好时运行 bash \"$dest/run.sh\"。"
    exit 1
fi
(cd "$disc" && sha256sum --check --quiet sha256.txt)
mkdir "$dest"
cd "$dest"
tar -xzf "$disc/repo.tgz"
python3 -m venv --without-pip .venv
dpkg-deb -x "$disc/mesa.deb" .venv/mesa
dpkg-deb -x "$disc/llvm.deb" .venv/mesa
PYTHONPATH="$disc/pip.zip" .venv/bin/python -m pip --isolated install \
    --no-index --no-compile --find-links="$disc/wheels" -r requirements.txt
bash run.sh
