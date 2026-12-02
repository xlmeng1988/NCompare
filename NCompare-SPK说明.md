# NCompare · 群晖 SPK 套件说明

把网页版文本 diff 工具打包成群晖 DSM 套件，安装后在 NAS 上以网页形式提供。

- 套件文件：`NCompare_1.0.0-0001_noarch.spk`
- 页面源文件：`NCompare.html`
- 构建脚本：`spk/build.sh`（改了 HTML 后执行 `sh spk/build.sh` 重新打包）

## 安装

1. DSM → 套件中心 → 右上角「手动安装」→ 选择 `NCompare_1.0.0-0001_noarch.spk`。
2. 出现「未知发行者 / 未签名套件」提示时选择继续安装（第三方包无 Synology 签名）。
   - 若被直接拒绝，到 套件中心 → 设置 → 常规 → 信任级别，改为「任何发行者」后再装。
3. 安装完成后在套件中心点「打开」，或直接访问 `http://<NAS 地址>:8899/index.html`。

## 运行方式

- 套件启动后监听 **8899** 端口，提供 `web/index.html` 静态页面。
- 服务优先使用已安装的 Python3（`/usr/local/bin/python3`、`/var/packages/Python3/target/bin/python3` 等路径）；都没有时退化为 busybox `nc` 的单页兜底，页面功能完全一致（比较全在浏览器本地完成，NAS 端只发页面）。
- 停止/启动/卸载走套件中心，日志在 `/var/packages/ncompare/var/server.log`。

## 说明与限制

- 包标识 `ncompare`，显示名 `NCompare`，`arch="noarch"`，DSM 7.0 及以上可用（未做 DSM 6.x 适配）。
- 端口 8899 若与现有服务冲突，安装时会被拦下；改端口请编辑 `spk/src/INFO` 里的 `adminport` 后重新执行 `sh spk/build.sh`。
- 页面无登录鉴权，局域网内任何人可访问；工具本身不上传、不保存任何文件内容。
- 卸载会连同 `/var/packages/ncompare/var` 一起清理。

## 目录结构

```
spk/
├── build.sh                # 打包脚本
└── src/
    ├── INFO                # 套件元数据（包名、显示名、端口等）
    ├── conf/
    │   ├── privilege       # DSM 7 强制要求的低权限运行配置
    │   ├── PkgIcon.png      # 72x72 图标
    │   └── PkgIcon_256.png  # 256x256 图标
    ├── scripts/
    │   ├── postinst
    │   ├── preuninst
    │   ├── postuninst
    │   └── start-stop-status
    ├── package.tgz         # 内层包（安装到 target/）
    └── pkg/
        ├── bin/server.py   # 静态服务
        ├── bin/serve-nc.sh # 无 Python 时的兜底
        └── web/index.html  # 比较工具页面
```
