#!/usr/bin/env python3
"""DSM webman CGI proxy: /api/* -> http://127.0.0.1:8899/api/*.

由 api.cgi 调用。只允许 /api/ 路径，目标地址固定为本机服务。
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

TARGET = "http://127.0.0.1:8899"
OUT = sys.stdout.buffer


def respond(status, ctype, body):
    head = ("Status: %d\r\nContent-Type: %s\r\n"
            "Cache-Control: no-store\r\nContent-Length: %d\r\n\r\n"
            % (status, ctype, len(body)))
    OUT.write(head.encode("latin-1") + body)
    OUT.flush()


def fail(code, message, status):
    body = json.dumps({"ok": False, "error": {"code": code, "message": message}},
                      ensure_ascii=False).encode("utf-8")
    respond(status, "application/json; charset=utf-8", body)


def main():
    params = urllib.parse.parse_qs(os.environ.get("QUERY_STRING", ""))
    target = (params.get("p") or [""])[0]
    split = urllib.parse.urlsplit(target)
    if split.scheme or split.netloc or not split.path.startswith("/api/"):
        fail("EINVAL", "无效的 API 路径", 400)
        return

    method = (os.environ.get("REQUEST_METHOD") or "GET").upper()
    if method not in ("GET", "POST"):
        fail("EINVAL", "只支持 GET/POST", 405)
        return

    try:
        length = int(os.environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        length = 0
    body = sys.stdin.buffer.read(length) if length > 0 else None

    url = TARGET + split.path
    if split.query:
        url += "?" + split.query
    req = urllib.request.Request(url, data=body, method=method)

    ctype = os.environ.get("CONTENT_TYPE") or os.environ.get("HTTP_CONTENT_TYPE")
    if ctype:
        req.add_header("Content-Type", ctype)
    for env, name in (
        ("HTTP_X_NCOMPARE_CONFIG", "X-NCompare-Config"),
        ("HTTP_ORIGIN", "Origin"),
        ("HTTP_SEC_FETCH_SITE", "Sec-Fetch-Site"),
    ):
        value = os.environ.get(env)
        if value:
            req.add_header(name, value)
    host = os.environ.get("HTTP_HOST")
    if not host:
        origin = os.environ.get("HTTP_ORIGIN") or ""
        host = urllib.parse.urlsplit(origin).netloc
    if host:
        req.add_header("Host", host)

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = resp.read()
            status = resp.status
            resp_ctype = resp.headers.get("Content-Type", "application/json; charset=utf-8")
    except urllib.error.HTTPError as e:
        data = e.read()
        status = e.code
        resp_ctype = e.headers.get("Content-Type", "application/json; charset=utf-8")
    except Exception as e:
        fail("EUNREACH", "NCompare 服务不可用：%s" % e, 502)
        return
    respond(status, resp_ctype, data)


if __name__ == "__main__":
    main()
