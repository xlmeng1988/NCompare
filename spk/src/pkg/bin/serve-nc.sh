#!/bin/sh
# 无 Python3 时的兜底：用 busybox nc 循环返回固定页面
# 用法: serve-nc.sh <port> <response-file>

PORT="$1"
RESP="$2"
NCPID=""

cleanup() {
  [ -n "$NCPID" ] && kill "$NCPID" 2>/dev/null
  exit 0
}
trap cleanup TERM INT HUP

while :; do
  /bin/busybox nc -l -p "$PORT" < "$RESP" >/dev/null 2>&1 &
  NCPID=$!
  wait "$NCPID"
done
