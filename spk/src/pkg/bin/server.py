#!/usr/bin/env python3
# 群晖文件比较 - 轻量静态服务
# 用法: server.py <port> <web-root>

import os
import sys
import http.server
import socketserver


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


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
    sys.stderr.write("serving %s on 0.0.0.0:%d\n" % (root, port))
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
