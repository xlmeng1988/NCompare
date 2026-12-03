#!/bin/sh
# 构建群晖 SPK 套件
# 页面源码在 web/，服务端源码在 spk/src/pkg/bin/，由 build.py 收集到临时目录打包
# 输出文件名取 spk/src/INFO 的 version/arch
# 用法: sh build.sh
set -e

ROOT=$(cd "$(dirname "$0")" && pwd)
SRC="$ROOT/src"

echo "== 设置执行权限"
chmod 755 "$SRC/scripts/"* "$SRC/pkg/bin/server.py" "$SRC/pkg/bin/serve-nc.sh" "$SRC/ui/api.cgi"

echo "== 打包（USTAR，剔除 macOS 元数据）"
python3 "$ROOT/build.py"
