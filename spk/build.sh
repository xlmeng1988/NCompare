#!/bin/sh
# 构建群晖 SPK 套件
# 页面源码在 web/，服务端源码在 spk/src/pkg/bin/，由 build.py 收集到临时目录打包
# 用法: sh build.sh
set -e

ROOT=$(cd "$(dirname "$0")" && pwd)
TOP=$(dirname "$ROOT")
SRC="$ROOT/src"
OUT="$TOP/NCompare_1.1.0-0006_x86_64.spk"

echo "== 设置执行权限"
chmod 755 "$SRC/scripts/"* "$SRC/pkg/bin/server.py" "$SRC/pkg/bin/serve-nc.sh"

echo "== 打包（USTAR，剔除 macOS 元数据）"
python3 "$ROOT/build.py"

echo "== 完成: $OUT"
ls -l "$OUT"
