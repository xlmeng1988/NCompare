#!/usr/bin/env python3
# NCompare - NAS 文件比较服务
# 用法: server.py <port> <web-root>

import os
import sys
import json
import stat
import hashlib
import urllib.parse
import http.server
import socketserver

DEFAULT_MAX_TEXT_MB = 12
MAX_TEXT_MB_CAP = 1024
MAX_LIST_ENTRIES = 3000
CHUNK = 1024 * 1024
SKIP_NAMES = {"@eaDir", "#recycle", "#snapshot", "@tmp", "lost+found"}


def detect_roots():
    env = os.environ.get("NCOMPARE_ROOTS", "").strip()
    if env:
        return [p for p in env.split(":") if p]
    found = []
    for base in ("/volume1", "/volume2", "/volume3", "/volume4",
                 "/volumeUSB1", "/volumeUSB2", "/volumeUSB3", "/volumeUSB4"):
        if os.path.isdir(base):
            found.append(base)
    return found or ["/volume1"]


ROOTS = [os.path.realpath(r) for r in detect_roots()]


def ok(data):
    data["ok"] = True
    return data


def err(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


def safe_path(raw):
    """把请求路径规范化，并限制在允许的挂载卷内。"""
    if not raw:
        return None
    p = os.path.realpath(os.path.abspath(raw))
    for root in ROOTS:
        prefix = root.rstrip("/") + os.sep
        if p == root or p.startswith(prefix):
            return p
    return None


def read_text(raw):
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8", "replace"), "utf-8 (BOM)"
    if raw[:2] == b"\xff\xfe":
        return raw[2:].decode("utf-16-le", "replace"), "utf-16le"
    if raw[:2] == b"\xfe\xff":
        return raw[2:].decode("utf-16-be", "replace"), "utf-16be"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        return raw.decode("gb18030"), "gbk"
    except UnicodeDecodeError:
        return raw.decode("utf-8", "replace"), "utf-8 (lossy)"


def looks_binary(head):
    """BOM 文本直接判为文本；否则按 NUL / 控制字符比例判断。"""
    if head.startswith(b"\xef\xbb\xbf") or head.startswith(b"\xff\xfe") or head.startswith(b"\xfe\xff"):
        return False
    sample = head[:8192]
    if not sample:
        return False
    nul = sample.count(0)
    ctrl = sum(1 for b in sample if b < 9 or (13 < b < 32 and b != 27))
    return nul > 0 or ctrl / len(sample) > 0.25


def config_path():
    explicit = os.environ.get("NCOMPARE_CONFIG")
    if explicit:
        return explicit
    var = os.environ.get("SYNOPKG_PKGVAR") or "/var/packages/ncompare/var"
    return os.path.join(var, "config.json")


_config_cache = {"key": None, "bytes": DEFAULT_MAX_TEXT_MB * 1024 * 1024}


def max_text_bytes():
    """读取 config.json 的 max_text_mb（默认 12，范围 1–1024），按 mtime 自动刷新。"""
    default = DEFAULT_MAX_TEXT_MB * 1024 * 1024
    path = config_path()
    try:
        st = os.stat(path)
    except OSError:
        return default
    key = (st.st_mtime_ns, st.st_size)
    if _config_cache["key"] == key:
        return _config_cache["bytes"]
    value = default
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        if not isinstance(cfg, dict):
            raise ValueError
        mb = cfg.get("max_text_mb", DEFAULT_MAX_TEXT_MB)
        if isinstance(mb, bool) or not isinstance(mb, int) or not (1 <= mb <= MAX_TEXT_MB_CAP):
            raise ValueError
        value = mb * 1024 * 1024
    except (OSError, ValueError, TypeError):
        value = default
    _config_cache["key"] = key
    _config_cache["bytes"] = value
    return value


def api_sys(params):
    roots = []
    for r in ROOTS:
        if os.path.isdir(r):
            roots.append({"path": r, "label": os.path.basename(r) or r})
    platform = "synology" if os.path.exists("/etc/synoinfo.conf") else "generic"
    return ok({
        "product": "NCompare",
        "version": "1.1.0",
        "platform": platform,
        "roots": roots,
        "max_text_bytes": max_text_bytes(),
    })


def api_list(params):
    raw = params.get("path", [""])[0] or (ROOTS[0] if ROOTS else "")
    p = safe_path(raw)
    if p is None:
        return err("EACCES", "路径不在允许的挂载卷内")
    if not os.path.isdir(p):
        return err("ENOTDIR", "不是目录：%s" % raw)
    try:
        names = os.listdir(p)
    except PermissionError:
        return err("EACCES", "没有读取权限：%s" % p)
    except OSError as e:
        return err("EIO", str(e))

    names.sort(key=lambda s: s.lower())
    entries = []
    truncated = False
    for name in names:
        if name in SKIP_NAMES:
            continue
        full = os.path.join(p, name)
        try:
            st = os.stat(full)
        except OSError:
            continue
        entries.append({
            "name": name,
            "path": full,
            "dir": stat.S_ISDIR(st.st_mode),
            "size": st.st_size if stat.S_ISREG(st.st_mode) else 0,
            "mtime": int(st.st_mtime),
        })
        if len(entries) >= MAX_LIST_ENTRIES:
            truncated = True
            break

    parent = None
    for root in ROOTS:
        if p != root and p.startswith(root.rstrip("/") + os.sep):
            parent = os.path.dirname(p)
            if parent and not (parent == root or parent.startswith(root.rstrip("/") + os.sep) or parent.startswith(root)):
                parent = root
            break

    return ok({
        "path": p,
        "parent": parent,
        "entries": entries,
        "truncated": truncated,
    })


def api_hash(params):
    raw = params.get("path", [""])[0]
    p = safe_path(raw)
    if p is None:
        return err("EACCES", "路径不在允许的挂载卷内")
    if not os.path.isfile(p):
        return err("ENOENT", "文件不存在：%s" % raw)

    wanted = []
    for a in params.get("algos", ["md5,sha1,sha256"])[0].split(","):
        a = a.strip().lower()
        if a in ("md5", "sha1", "sha256", "sha512") and a not in wanted:
            wanted.append(a)
    if not wanted:
        wanted = ["md5", "sha1", "sha256"]

    objs = {a: hashlib.new(a) for a in wanted}
    size = 0
    try:
        with open(p, "rb") as f:
            while True:
                block = f.read(CHUNK)
                if not block:
                    break
                size += len(block)
                for o in objs.values():
                    o.update(block)
    except PermissionError:
        return err("EACCES", "没有读取权限：%s" % p)
    except OSError as e:
        return err("EIO", str(e))

    st = os.stat(p)
    return ok({
        "path": p,
        "size": size,
        "mtime": int(st.st_mtime),
        "hashes": {a: objs[a].hexdigest() for a in wanted},
    })


def api_text(params):
    raw = params.get("path", [""])[0]
    p = safe_path(raw)
    if p is None:
        return err("EACCES", "路径不在允许的挂载卷内")
    if not os.path.isfile(p):
        return err("ENOENT", "文件不存在：%s" % raw)

    try:
        st = os.stat(p)
    except OSError as e:
        return err("EIO", str(e))

    limit = max_text_bytes()
    if st.st_size > limit:
        return err("EFBIG", "文件 %s 超过文本比较上限 %d MB"
                   % (raw, limit // (1024 * 1024)))

    try:
        with open(p, "rb") as f:
            raw_bytes = f.read()
    except PermissionError:
        return err("EACCES", "没有读取权限：%s" % p)
    except OSError as e:
        return err("EIO", str(e))

    binary = looks_binary(raw_bytes[:8192])
    if binary:
        return ok({
            "path": p,
            "size": st.st_size,
            "mtime": int(st.st_mtime),
            "binary": True,
            "text": "",
            "encoding": "binary",
        })

    text, enc = read_text(raw_bytes)
    return ok({
        "path": p,
        "size": st.st_size,
        "mtime": int(st.st_mtime),
        "binary": False,
        "text": text,
        "encoding": enc,
    })


def api_probe(params):
    """只读文件头，判断文本/二进制，供前端自动选择比较模式。"""
    raw = params.get("path", [""])[0]
    p = safe_path(raw)
    if p is None:
        return err("EACCES", "路径不在允许的挂载卷内")
    if not os.path.isfile(p):
        return err("ENOENT", "文件不存在：%s" % raw)
    try:
        st = os.stat(p)
        with open(p, "rb") as f:
            head = f.read(8192)
    except PermissionError:
        return err("EACCES", "没有读取权限：%s" % p)
    except OSError as e:
        return err("EIO", str(e))
    return ok({
        "path": p,
        "size": st.st_size,
        "mtime": int(st.st_mtime),
        "binary": looks_binary(head),
    })


ROUTES = {
    "/api/sys": api_sys,
    "/api/list": api_list,
    "/api/hash": api_hash,
    "/api/text": api_text,
    "/api/probe": api_probe,
}


class Handler(http.server.SimpleHTTPRequestHandler):
    server_version = "NCompare/1.1"
    protocol_version = "HTTP/1.1"

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        route = ROUTES.get(parsed.path)
        if route is not None:
            params = urllib.parse.parse_qs(parsed.query)
            try:
                self.send_json(route(params))
            except Exception as e:  # 兜底，避免服务因单次请求崩溃
                self.send_json(err("EINTERNAL", str(e)), 500)
            return
        if parsed.path.startswith("/api/"):
            self.send_json(err("ENOENT", "未知接口"), 404)
            return
        super().do_GET()

    def do_POST(self):
        self.send_json(err("EINVAL", "只支持 GET"), 405)


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8899
    root = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "web"
    )
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        sys.stderr.write("web root not found: %s\n" % root)
        return 1
    os.chdir(root)
    httpd = Server(("0.0.0.0", port), Handler)
    sys.stderr.write("serving %s on 0.0.0.0:%d roots=%s\n"
                     % (root, port, ",".join(ROOTS)))
    sys.stderr.flush()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
