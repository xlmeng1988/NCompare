#!/usr/bin/env python3
"""只读校验生成的 SPK：拆包并检查 DSM 7 的格式要求。

用法（仓库根目录）: python3 spk/verify_spk.py [xxx.spk]
不带参数时自动选仓库根目录下最新的 .spk。

检查项：
  * outer 是否为官方要求的「未压缩」tar（gzip 会被 DSM 判为格式不正确）
  * tar 是否标准 ustar、有无 PAX / AppleDouble 头、有无 ./ 前缀
  * INFO 是否第一个成员、行语法、必填字段
  * checksum 是否等于 package.tgz 的 md5
  * package.tgz 是否有效 tar.gz、是否 ustar
  * conf/privilege、scripts/start-stop-status 是否存在
"""

import glob
import gzip
import hashlib
import io
import os
import sys
import tarfile

REQUIRED = ["package", "version", "os_min_ver", "arch", "description", "maintainer"]
REQUIRED_MEMBERS = ["conf/privilege", "scripts/start-stop-status"]


def md5(data):
    return hashlib.md5(data).hexdigest()


def parse_info(raw):
    text = raw.decode("utf-8")
    meta, bad = {}, []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if "=" not in line:
            bad.append(line)
            continue
        key, value = line.split("=", 1)
        if len(value) < 2 or not (value.startswith('"') and value.endswith('"')):
            bad.append(line)
            continue
        meta[key] = value[1:-1]
    return meta, bad


def pick_default():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates = glob.glob(os.path.join(root, "*.spk"))
    if not candidates:
        return None
    return max(candidates, key=os.path.getmtime)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else pick_default()
    if not path or not os.path.isfile(path):
        print("找不到 SPK，请在仓库根目录运行，或显式传路径")
        return 1

    problems = []
    with open(path, "rb") as f:
        blob = f.read()

    print("文件:", path, os.path.getsize(path), "bytes")
    gz = blob[:2] == b"\x1f\x8b"
    print("外层压缩:", "gzip" if gz else "未压缩 tar")
    if gz:
        problems.append("外层 SPK 是 gzip；官方 SPK 是未压缩的 POSIX tar")
        try:
            raw = gzip.decompress(blob)
        except Exception as exc:
            print("!! gzip 解压失败:", exc)
            return 2
    else:
        raw = blob

    first = raw[:512]
    first_name = first[:100].split(b"\0")[0].decode("utf-8", "replace")
    first_magic = first[257:263]
    print("解压后 tar:", len(raw), "bytes；第一个成员:", repr(first_name),
          "；magic:", first_magic)
    if first_name != "INFO":
        problems.append("INFO 不是外层 tar 的第一个成员")
    if first_magic != b"ustar\x00":
        problems.append("外层 tar 不是标准 ustar（magic=%r）" % first_magic)

    try:
        outer = tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz" if gz else "r:")
        members = outer.getmembers()
    except Exception as exc:
        print("!! tar 打开失败:", exc)
        return 2

    print("\n外层成员:")
    for m in members:
        print("  %-28s type=%s mode=%o size=%d" % (m.name, m.type, m.mode, m.size))
    if any(m.name == "." or m.name.startswith("./") for m in members):
        problems.append("存在 ./ 前缀条目（DSM 解析器不接受）")
    if any(m.pax_headers for m in members):
        problems.append("存在 PAX 扩展头")
    if any(os.path.basename(m.name).startswith("._") or
           os.path.basename(m.name) == ".DS_Store" for m in members):
        problems.append("存在 macOS 元数据文件（._* / .DS_Store）")

    names = {m.name for m in members}
    for req in REQUIRED_MEMBERS:
        if req not in names:
            problems.append("缺少 %s" % req)
    for req in ("INFO", "package.tgz"):
        if req not in names:
            problems.append("缺少 %s" % req)
    if problems and not {"INFO", "package.tgz"} <= names:
        report(path, problems)
        return 2

    try:
        info_raw = outer.extractfile("INFO").read()
        pkg = outer.extractfile("package.tgz").read()
    except Exception as exc:
        print("!! 读取 INFO/package.tgz 失败:", exc)
        return 2

    meta, bad = parse_info(info_raw)
    print("\nINFO 内容:")
    for key, value in meta.items():
        print("  %s=%r" % (key, value))
    if bad:
        problems.append("INFO 有语法异常的行: %r" % bad)
    missing = [k for k in REQUIRED if k not in meta]
    if missing:
        problems.append("INFO 缺少必填字段: %s" % missing)

    actual = md5(pkg)
    declared = meta.get("checksum", "")
    print("\nchecksum(INFO):   ", declared or "<缺失>")
    print("md5(package.tgz):", actual)
    if not declared:
        problems.append("INFO 缺少 checksum")
    elif declared != actual:
        problems.append("checksum 与 package.tgz 的 md5 不一致")

    try:
        inner_raw = gzip.decompress(pkg)
        inner_magic = inner_raw[:512][257:263]
        inner = tarfile.open(fileobj=io.BytesIO(pkg), mode="r:gz")
        print("\npackage.tgz 成员:")
        for m in inner.getmembers():
            print("  %-28s type=%s size=%d" % (m.name, m.type, m.size))
        if inner_magic != b"ustar\x00":
            problems.append("package.tgz 不是标准 ustar（magic=%r）" % inner_magic)
    except Exception as exc:
        problems.append("package.tgz 不是有效的 tar.gz: %s" % exc)

    report(path, problems)
    return 2 if problems else 0


def report(path, problems):
    print()
    if problems:
        print("发现 %d 个问题:" % len(problems))
        for item in problems:
            print("  -", item)
    else:
        print("结构检查通过。若 DSM 仍报「格式不正确」，"
              "请到 NAS 上看 /var/log/synopkg.log 与 `synopkg install` 的输出。")


if __name__ == "__main__":
    sys.exit(main())
