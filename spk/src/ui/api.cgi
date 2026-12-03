#!/bin/sh
# DSM webman CGI 入口：把 /api/* 代理到本机 8899 的 NCompare 服务
DIR=$(cd "$(dirname "$0")" && pwd)
for p in /usr/local/bin/python3 /usr/bin/python3 /bin/python3 \
         /var/packages/Python3/target/bin/python3 \
         /var/packages/Python3.9/target/bin/python3 \
         /var/packages/python3/target/bin/python3 ; do
  if [ -x "$p" ]; then
    exec "$p" "$DIR/api_proxy.py"
  fi
done
if command -v python3 >/dev/null 2>&1; then
  exec python3 "$DIR/api_proxy.py"
fi
printf 'Content-Type: application/json; charset=utf-8\r\n\r\n'
printf '{"ok":false,"error":{"code":"ENOPY","message":"python3 not found"}}'
