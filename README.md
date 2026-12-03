# NCompare · 群晖 SPK 套件说明

跑在群晖 NAS 上的文件比较工具：直接在网页里浏览共享目录，比较两个文件的文本差异或二进制哈希。NAS 文件不经过浏览器上传；读取和哈希在 NAS 本地完成，文本差异在浏览器里计算。

当前定位：**NAS 文件比较工具（仅群晖 DSM 7）**，其他品牌 NAS 后续支持。

- 套件文件：`NCompare_<version>_<arch>.spk`（构建产物，不入库；执行 `sh spk/build.sh` 生成，文件名取自 `spk/src/INFO` 的 `version` / `arch`）
- 页面源文件：`web/index.html`（单文件应用，浏览器直接打开即可本地使用）
- 构建脚本：`spk/build.sh`（改了页面或服务端后执行 `sh spk/build.sh` 重新打包）

## 功能

| 模式 | 状态 | 说明 |
| --- | --- | --- |
| 文本比较 | 可用 | 并排 / 统一视图、行内字符级高亮、相同行折叠（上下文 3/5/10）、忽略空白与大小写、导出 unified patch |
| 二进制校验 | 可用 | 对比两个文件的 MD5 / SHA-1 / SHA-256，给出「完全相同 / 内容不同」结论，哈希可一键复制 |

选中两个文件后会自动探测类型：都是文本时用文本比较，任一为二进制时自动切换到二进制校验，也可以手动切换模式。

所有比较模式都支持两种取材方式：

1. **NAS 文件**：点击文件卡片打开浏览弹窗，按卷 → 目录逐级选择（默认从上次访问的目录开始）。
2. **本地文件**：可点击选择或直接拖拽文件到卡片里。

## 安装

1. DSM → 套件中心 → 右上角「手动安装」→ 选择刚构建生成的 `NCompare_*.spk`。
2. 安装时会出现「第三方 / 未经验证」的警告，确认继续即可。DSM 7 已移除「信任级别 / 任何发行者」设置，找不到该选项是正常的。
3. 安装完成后在套件中心点「打开」，会在 DSM 桌面窗口中打开；也可以直接访问 `http://<NAS 地址>:8899/index.html`。

升级安装覆盖旧版时，DSM 会自动停旧服务、装新版本；版本号需比已装版本大——发版前先修改 `spk/src/INFO` 的 `version`，再重新构建。

## 运行方式

- 监听 **8899** 端口，由 `bin/server.py` 同时提供静态页面和 `/api/*` 接口。
- 服务启动时探测 Python3（`/usr/local/bin/python3`、`/var/packages/Python3/target/bin/python3` 等）；找不到时退化为 busybox `nc` 静态兜底，此时页面自动进入「本地文件模式」，只能比较浏览器本地文件。
- 允许访问的根目录：`/volume1` ~ `/volume4`、`/volumeUSB1` ~ `/volumeUSB4`（存在即启用）。可用环境变量 `NCOMPARE_ROOTS`（冒号分隔）覆盖，便于本机调试。
- 停止/启动/卸载走套件中心，日志在 `/var/packages/ncompare/var/server.log`。

## DSM 桌面应用

安装并启动套件后，DSM 主菜单/桌面会出现 NCompare 图标，点击会在 DSM 窗口内打开；套件中心的「打开」也走桌面应用。

- 桌面应用加载包内的 `ui/index.html`，页面通过 `ui/api.cgi` 同源代理调用本机 8899 服务，所以用 **HTTPS** 访问 DSM 也能正常使用。
- 直接访问 `http://<NAS 地址>:8899/index.html` 仍然可用。
- 代理需要 Python3；没有 Python3 时桌面应用会退化为「本地文件模式」。
- 首次安装/升级后如果桌面没有出现图标，刷新 DSM 或重新登录。

## 共享文件夹权限

DSM 7 会把套件作为**系统内部用户**运行（`run-as: package`，用户名默认取包名，即 `ncompare`），它与你的 DSM 账号无关，默认没有任何共享文件夹权限。浏览目录提示 `EACCES` 时：

1. 控制面板 → 共享文件夹 → 选中目标共享文件夹 → 编辑 → 权限；
2. 用户类型切换为「系统内部用户」，找到 `ncompare`，勾选「只读」；
3. 有提示时选择应用到子文件夹和文件；对需要访问的共享文件夹重复操作；
4. 仍不可读时，用 File Station → 右键文件夹 → 属性 → 权限 检查父目录的「遍历 / 列出」权限。

实际用户名可用 SSH 确认：`sudo grep -E 'run-as|username|groupname' /var/packages/ncompare/conf/privilege`。

## 接口

除 `POST /api/config` 外均为只读 GET。

| 接口 | 参数 | 作用 |
| --- | --- | --- |
| `/api/sys` | 无 | 返回产品信息、平台、可用卷、文本大小上限 |
| `/api/list` | `path` | 列出目录内容（过滤 `@eaDir`、`#recycle`、`#snapshot`、`@tmp`） |
| `/api/hash` | `path`、`algos` | 分块读取文件，计算 md5/sha1/sha256（可选 sha512） |
| `/api/text` | `path` | 读取文本（默认 ≤12 MB，可通过配置调整），自动识别 UTF-8 / GBK / UTF-16，二进制文件返回标记 |
| `/api/probe` | `path` | 读取文件头，判断文本/二进制和大小（供自动选择模式） |
| `POST /api/config` | JSON `{"max_text_mb": N}` | 保存文本比较上限（写入 `var/config.json`，供前端设置使用；需带 `X-NCompare-Config: 1`，仅接受同源请求） |

所有读路径经 `realpath` 校验，必须落在允许的卷内，越界返回 `EACCES`；除保存配置外，不提供写入、删除共享文件的能力。

## 说明与限制

- 包标识 `ncompare`，显示名 `NCompare`，`arch="x86_64"`（DS923+ 等 Intel/AMD 机型），DSM 7.0 及以上（未适配 DSM 6.x）。
- SPK 外层是**未压缩的 POSIX ustar tar**（官方 pkgscripts/spksrc 都用 `tar cpf`）；只有内层 `package.tgz` 是 gzip。把外层压成 gzip 会报「套件文件格式不正确」。
- 端口 8899 冲突时安装会被拦下；改端口请编辑 `spk/src/INFO` 的 `adminport` 后重新打包。
- 套件以系统内部用户运行，**只能读取被授权的共享文件夹**，授权步骤见「共享文件夹权限」。
- 页面无登录鉴权，局域网内可访问；服务只读取共享文件，不上传、不在共享目录落盘副本；唯一的写操作是把文本上限写入套件自己的 `var/config.json`。配置接口靠同源请求 + `X-NCompare-Config` 头拦截普通跨站提交，但仍建议只把 8899 暴露在可信局域网，或用防火墙限制来源。
- 文本模式单个文件上限由配置决定（默认 12 MB：NAS 模式用套件配置，纯本地模式用浏览器设置，见「配置」）；NAS 文件哈希无大小限制（GB 级文件需等待读完），本地文件哈希上限 1 GB（超出时页面会提示先放到 NAS）。
- 本地文件模式下，浏览器在非 HTTPS 页面里拿不到 `crypto.subtle`，SHA-1/SHA-256 会显示「不可用」，此时仍有 MD5 可用；要完整校验请用 NAS 文件。
- 卸载会连带清理 `/var/packages/ncompare/var`。

## 配置

文本比较上限默认 **12 MB**。NAS 模式下，页面右上角「设置」可直接修改（范围 1–64 MB，写入套件的 `config.json`，所有客户端和本地文件都使用这个值）；纯本地打开页面时，设置仅保存在浏览器 localStorage（范围 1–1024 MB）。也可以手工编辑配置文件：

```sh
sudo mkdir -p /var/packages/ncompare/var
echo '{"max_text_mb": 32}' | sudo tee /var/packages/ncompare/var/config.json
sudo chmod 644 /var/packages/ncompare/var/config.json
```

- 手工编辑时 `max_text_mb` 取整数，范围 1–1024；文件缺失、格式错误或超出范围时回退到 12。网页设置最多到 64 MB，需要更大时手工改文件。
- 服务端按文件 mtime 自动重读配置；前端保存后立即更新本页上限，手工改文件则刷新页面即可（`/api/sys` 会返回新的 `max_text_bytes`），不需要重启套件。
- 该文件位于 `var` 目录，升级套件会保留。若前端保存提示没有写入权限，检查 `/var/packages/ncompare/var` 是否可被 `ncompare` 用户写入。

## 构建与校验

```sh
sh spk/build.sh            # 生成根目录下的 NCompare_<version>_<arch>.spk
python3 spk/verify_spk.py  # 只读校验：INFO 首项、ustar、checksum、内层包
```

## 目录结构

```
web/
└── index.html              # 页面源码（单文件应用，浏览器可直接打开）

spk/
├── build.sh                # 打包入口
├── build.py                # 收集 web/、ui/ 与 bin/，生成 package.tgz 和外层 SPK
├── verify_spk.py           # 只读校验 SPK 结构
└── src/
    ├── INFO                # 套件元数据（包名、版本、端口、描述）
    ├── PACKAGE_ICON.PNG    # 72x72 图标（DSM 7 从 SPK 根目录读取）
    ├── PACKAGE_ICON_256.PNG # 256x256 图标
    ├── conf/
    │   └── privilege       # DSM 7 强制要求的低权限运行配置
    ├── scripts/
    │   ├── preinst
    │   ├── postinst
    │   ├── preuninst
    │   ├── postuninst
    │   ├── preupgrade
    │   ├── postupgrade
    │   └── start-stop-status
    ├── ui/
    │   ├── config          # DSM 桌面应用注册
    │   ├── ncompare.js     # ExtJS AppWindow
    │   ├── api.cgi         # CGI 入口（代理到 8899）
    │   ├── api_proxy.py    # CGI 代理实现
    │   └── images/         # 桌面图标
    └── pkg/
        └── bin/
            ├── server.py   # 静态服务 + /api（目录/文本/哈希）
            └── serve-nc.sh # 无 Python 时的兜底
```

构建时 `web/`、`spk/src/ui/` 和 `spk/src/pkg/bin/` 会被收集成 `package.tgz` 里的 `web/`、`ui/` 与 `bin/`；`ui/index.html` 从 `web/index.html` 复制生成，源码目录不产生中间文件。

注意：DSM 的升级路径会调用 `scripts/` 下的 `preinst`、`preupgrade`、`postupgrade` 等脚本。即使没有额外逻辑也要保留这些空脚本，否则在已安装旧版的情况下覆盖安装可能报「套件文件格式不正确」。
