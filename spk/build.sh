#!/bin/sh
# 构建群晖 SPK 套件
# 用法: sh build.sh
set -e

ROOT=$(cd "$(dirname "$0")" && pwd)
TOP=$(dirname "$ROOT")
SRC="$ROOT/src"
OUT="$TOP/NCompare_1.0.0-0001_noarch.spk"

echo "== 同步页面到套件目录"
cp "$TOP/NCompare.html" "$SRC/pkg/web/index.html"

echo "== 设置执行权限"
chmod 755 "$SRC/scripts/"* "$SRC/pkg/bin/server.py" "$SRC/pkg/bin/serve-nc.sh"

echo "== 生成 package.tgz"
rm -f "$SRC/package.tgz"
( cd "$SRC/pkg" && tar -czf "$SRC/package.tgz" bin web )

echo "== 生成 SPK"
rm -f "$OUT"
( cd "$SRC" && tar -czf "$OUT" INFO package.tgz conf scripts )

echo "== 完成: $OUT"
ls -l "$OUT"
