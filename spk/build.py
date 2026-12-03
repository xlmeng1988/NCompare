#!/usr/bin/env python3
"""构建群晖 SPK。

源码布局：
  * 页面源码在仓库根目录 web/（单文件应用，浏览器可直接打开）
  * 服务端源码在 spk/src/pkg/bin/
  * 构建时把两者收集到临时目录，再打成 package.tgz（安装到 target/ 的内容）

DSM 7 对包的要求：
  * SPK 外层是「未压缩」的标准 ustar tar（社区 spksrc 用 tar cpf，不是 tar czf）；
    只有里面的 package.tgz 是 gzip
  * 不能带 macOS 的 `._xxx` / PAX 头，不能有 `./` 前缀
  * INFO 必须是第一个成员
  * INFO 里必须有 checksum="<package.tgz 的 md5>"
  * package.tgz 是安装到 target/ 的内容
  * 输出文件名取 INFO 里的 version/arch：NCompare_<version>_<arch>.spk
"""

import hashlib
import os
import re
import shutil
import tarfile
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(ROOT)
SRC = os.path.join(ROOT, "src")
WEB_SRC = os.path.join(TOP, "web")

SKIP_NAMES = {".DS_Store", "__MACOSX", "__pycache__"}
STAGE_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "._*", "__MACOSX")


def clean(info):
    base = os.path.basename(info.name.rstrip("/"))
    if (base.startswith("._") or base in SKIP_NAMES or base.endswith(".pyc")
            or info.name.startswith("__MACOSX")):
        return None
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    info.pax_headers = {}
    info.mtime = int(info.mtime)
    if info.isdir():
        info.mode = 0o755
    else:
        executable = bool(info.mode & 0o111) or info.name.startswith("scripts/")
        info.mode = 0o755 if executable else 0o644
    return info


def add(tar, path, arcname):
    tar.add(path, arcname=arcname, recursive=True, filter=clean)


def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stage_payload(stage):
    """把 package.tgz 的内容收集到临时目录：bin、web、ui。"""
    shutil.copytree(os.path.join(SRC, "pkg", "bin"), os.path.join(stage, "bin"),
                    ignore=STAGE_IGNORE)
    shutil.copytree(WEB_SRC, os.path.join(stage, "web"), ignore=STAGE_IGNORE)
    ui_stage = os.path.join(stage, "ui")
    shutil.copytree(os.path.join(SRC, "ui"), ui_stage, ignore=STAGE_IGNORE)
    shutil.copy2(os.path.join(WEB_SRC, "index.html"), os.path.join(ui_stage, "index.html"))


def build_package_tgz(dest, stage):
    with tarfile.open(dest, "w:gz", format=tarfile.USTAR_FORMAT) as t:
        for entry in ("bin", "web", "ui"):
            add(t, os.path.join(stage, entry), entry)


def load_info():
    text = open(os.path.join(SRC, "INFO"), encoding="utf-8").read()
    if "__CHECKSUM__" not in text:
        raise SystemExit('src/INFO 缺少 checksum="__CHECKSUM__" 占位')
    return text


def info_field(text, key):
    match = re.search(r'^%s="([^"]*)"' % re.escape(key), text, re.MULTILINE)
    if not match:
        raise SystemExit("src/INFO 缺少 %s 字段" % key)
    return match.group(1)


def render_info(text, package_tgz):
    return text.replace("__CHECKSUM__", md5_of(package_tgz))


def build_spk(info_text, package_tgz, out):
    if os.path.exists(out):
        os.remove(out)
    tmpdir = tempfile.mkdtemp(prefix="ncinfo")
    info_path = os.path.join(tmpdir, "INFO")
    with open(info_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(info_text)
    # 外层 SPK 必须是未压缩的 ustar tar；压缩的 SPK 会被 DSM 判为「格式不正确」
    with tarfile.open(out, "w", format=tarfile.USTAR_FORMAT) as t:
        add(t, info_path, "INFO")
        add(t, package_tgz, "package.tgz")
        # DSM 7 的 Package Center 从 SPK 根目录读取图标
        for name in ("PACKAGE_ICON.PNG", "PACKAGE_ICON_256.PNG"):
            add(t, os.path.join(SRC, name), name)
        for entry in ("conf", "scripts"):
            add(t, os.path.join(SRC, entry), entry)
    os.remove(info_path)
    os.rmdir(tmpdir)


def main():
    info_text = load_info()
    out = os.path.join(TOP, "NCompare_%s_%s.spk" % (
        info_field(info_text, "version"),
        info_field(info_text, "arch"),
    ))

    with tempfile.TemporaryDirectory(prefix="ncbuild") as tmp:
        stage = os.path.join(tmp, "stage")
        package = os.path.join(tmp, "package.tgz")
        stage_payload(stage)
        build_package_tgz(package, stage)
        build_spk(render_info(info_text, package), package, out)

        # 自检：外层是未压缩 tar、INFO 是第一项、checksum 与包内 package.tgz 一致
        with open(out, "rb") as f:
            assert f.read(2) != b"\x1f\x8b", "外层 SPK 不能是 gzip"
        with tarfile.open(out, "r:") as t:
            members = t.getmembers()
            assert members[0].name == "INFO", "INFO 不是第一个条目"
            assert not any(m.pax_headers for m in members), "存在 PAX 扩展头"
            info = t.extractfile("INFO").read().decode("utf-8")
            fitted = os.path.join(tmp, "p.tgz")
            with open(fitted, "wb") as f:
                f.write(t.extractfile("package.tgz").read())
        checksum = [l.split('"')[1] for l in info.splitlines()
                    if l.startswith("checksum=")][0]
        actual = md5_of(fitted)
        assert checksum == actual, "checksum 不匹配: %s vs %s" % (checksum, actual)

    print("built:", out, os.path.getsize(out), "bytes")
    print("checksum:", checksum)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
