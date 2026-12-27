# Labplus 多主控自托管发布

使用宝塔 Linux 面板时请按[宝塔部署指南](BAOTA.md)操作，专用入口为 `bash panel.sh`。以下普通安装模式用于独立管理 Nginx 的主机。

## 运维人员

发布包用于独立 Linux 主机。需要 systemd、Nginx、curl、flock、域名解析、有效的 HTTPS 证书和位于 `/usr/bin/node` 的 Node.js 24 或更高版本。先启动 Nginx 并确认证书位于 `/etc/letsencrypt/live/<域名>/`。安装脚本管理 `/opt/labplus`、`/etc/nginx/conf.d/labplus.conf` 和 `labplus.service`，不签发证书。首次安装要求这两个配置名未被占用。已有网关或不同目录结构时，请先审核和适配模板。

只手动上传 `.tar.gz` 及其 `.sha256` 到非网站目录。先从本机独立核对 SHA-256，再解压可信归档。使用普通用户解压，确认目录仅管理员可写后再以管理员身份运行脚本。用真实主机名替换下面的示例。

```bash
sha256sum -c labplus_*-*.tar.gz.sha256
tar -xzf labplus_*-*.tar.gz
cd release
bash deploy.sh verify
sudo bash deploy.sh install board.example.org
bash deploy.sh check board.example.org
```

后续将新版本解到另一个空目录，执行 `sudo bash deploy.sh update board.example.org`。只在已安装的同一域名使用。入口检查失败会尝试恢复上一版，可执行 `sudo bash deploy.sh rollback board.example.org` 切回。切换时 MCP 会短暂重启。回滚网站不会改写用户电脑或开发板。保留旧目录和独立备份，勿公开部署根目录、源码、个人配置、证书私钥或模型核对包。

| URL | 内容 |
| --- | --- |
| `/wiki/`、`/docs/` | 浏览器 Wiki、学习手册 |
| `/mcp` | 知识库 Streamable HTTP POST，只读，不操作板卡 |
| `/install/`、`/install/install.ps1` | Windows 安装与维护页面、PowerShell 脚本 |
| `/plugin/latest.json` | 当前插件版本、文件名、字节数与 SHA-256 |
| `/firmware/catalog.json` | 此版本的应用升级清单，设备分区必须匹配 |

将 Nginx 的 `root` 保持在 `current/public`。MCP 仅监听 `127.0.0.1:8787`，拒绝浏览器 Origin。公开域名下的固件二进制与知识库内容可被下载。内部试用需在网关限制来源。HTTPS 是下载信任边界，同站哈希用于检查传输完整性，未配置独立签名。

## 用户安装与升级

### Windows 新用户

在 Windows 10/11 x64 或 ARM64 上打开本站的 `/install/`，选择 WorkBuddy 或 Codex 和要执行的操作。确认 HTTPS 地址属于发布者，在普通 PowerShell 中运行页面生成的命令。页面校验脚本摘要，脚本从同一站点读取 `/plugin/latest.json`，核对包名、版本、字节数及 SHA-256。只在测试中允许本机回环 HTTP。请遵守单位的脚本执行策略，勿关闭证书校验。需要 Windows 自带的 PowerShell 5.1、curl.exe 和 tar.exe。已下载且独立核对过的脚本也可以直接执行。

```powershell
.\install.ps1 -Client workbuddy -BaseUrl https://board.example.org
.\install.ps1 -Client workbuddy -Action check-update
```

安装脚本优先使用 PATH 中的 Node.js 24+。缺少时从 nodejs.org 下载对应架构的便携版 node.exe，按脚本固定的 SHA-256 验证后存入 `~/.labplus/runtime`，不改系统 PATH。设备命令使用安装时的绝对路径。首次缺少运行时需要联网。重新发布运行时版本时同步更新脚本的两个摘要和测试。可选操作有 `install`、`version`、`check-update`、`update`、`rollback`、`uninstall`。卸载解除注册，历史版本、运行时和备份留在用户目录。

WorkBuddy 先启动一次，再从托盘退出。脚本在 `~/.workbuddy/skills/labplus-development` 写入技能，将 `labplus-knowledge` 合入 `~/.workbuddy/mcp.json`，修改前在 `~/.workbuddy/labplus-backups` 备份，请勿分享备份。遇到已有同名手动配置或本地更改会停止，先自行保留和处理冲突。旧版手动导出用户先用旧版命令解除管理，再检查客户端中的手动条目。重启客户端后自行核对并确认信任。Codex 需要终端能运行 `codex.exe --version`，用客户端原生命令注册。新建对话请求调用 `list_boards` 并运行设备工具的 `--help`，不需要连接开发板。

### npm 用户

此入口需要 Node.js 24+、npm，以及所选客户端。Codex 和 Claude Code 的原生命令需要在 PATH 中可直接运行。用实际 HTTPS 站点替换示例域名，文件名取自 `/plugin/latest.json`。

```bash
npx -y --ignore-scripts https://board.example.org/plugin/labplus-plugin-0.2.2.tgz install codex --base-url https://board.example.org
```

把 `codex` 换为 `claude` 或 `workbuddy` 选择客户端。WorkBuddy 首次安装可在命令末尾追加 `--configure-workbuddy` 启用上述配置管理。省略时保留手动导出模式，用户自行导入输出目录里的 `skills/labplus-development` 和 `workbuddy.json`，升级和回滚后重新导入，卸载后自行移除。

可用 `npm install -g --ignore-scripts https://board.example.org/plugin/labplus-plugin-0.2.2.tgz` 获得下列 `labplus` 命令，也可用上面的 `npx -y --ignore-scripts <包地址>` 替换命令开头的 `labplus`。

```bash
labplus version codex
labplus check-update codex
labplus update codex
labplus rollback codex
labplus device codex inspect --port COM79 --fields identity,storage,runtime
labplus device codex firmware check --port COM79
labplus uninstall codex
```

串口仅为示例。设备命令每天至多尝试一次联网检查插件更新，离线也可继续操作。升级下载同一站点的新版，检查大小和 SHA-256 后离线安装，保留上一个版本供切回。命令更新客户端插件，单独全局安装的启动命令仍按 npm 管理。卸载解除注册并保留本机目录。服务器更新编程指导和示例后，新任务会重新请求匹配的知识，无需重装插件。固定安全规则、CLI、安装程序变更仍需升级插件。

固件升级独立执行。先核对板型、当前版本、目标版本、USB 接口和分区，并确认允许重启。关闭串口占用和当前程序后，用 `labplus device codex firmware update --port COM79 --version <清单版本>`。仅适用于已运行匹配布局的设备。空板、分区不符或工具不能验证身份时停止，联系维护人员。此命令不支持全片刷写。

## 维护者重新打包

在仓库根目录使用项目文档 Python 环境、已安装依赖的 `host/knowledge-mcp`、Node.js 24 与 npm。将 $Runtime 设为新的外部目录。构建脚本在隔离目录用本地 Device Core 替换 CLI 锁定依赖中的同版本 SDK 源码，保留原依赖与许可证。确保构建版本唯一，提供新的外部输出目录。发布前核对第三方许可和包内容。包名为 `@labplus/plugin`，禁用 npm 公共发布。保留插件版本号时不要更换该版本的内容。

```powershell
npm ci --prefix host/device-cli --ignore-scripts --no-audit --no-fund
python -B tools/labplus/release/build_runtime.py $Runtime
python -B tools/labplus/release/test_plugin.py $Runtime
python -B tools/labplus/release/test_windows.py $Runtime
python -B tools/labplus/release/build.py $Build $Runtime $Out
python -B tools/labplus/release/models.py "$Out/release/public/wiki/labplus.json" $Review $EspDlModels $EspSr
```

`$EspDlModels` 为 ESP-DL 提交 `6d3c4da1087d35916858dd0f9b3e9d6a85186e11` 的 models 目录，`$EspSr` 为 ESP-SR 2.6.0 组件目录。`$Review` 必须单独存放。核对包不附照片，按 catalog.json 选择文件，模型和数据集再分发条款由发布者逐项确认。每个板型附对应固件版本及知识快照。服务器更新会保留已有的历史固件、插件下载和不同固件版本的 MCP 快照，当前 Wiki 与手册随新包切换。相同固件版本只允许替换知识快照，二进制变动需更换版本号。同一插件版本的包必须逐字节相同。

## English quick reference

For BaoTa Linux, follow the [panel instructions](BAOTA.md). Run `bash panel.sh verify`, then `bash panel.sh install board.example.org` as an administrator. Add `include /opt/labplus/current/panel-nginx.conf;` inside the dedicated HTTPS server block in the panel and run `bash panel.sh check board.example.org`. Use the same panel entry point for updates and rollback. The panel manages certificates and Nginx reloads.

Build from the repository root with the commands above. Use an empty external output directory and build the runtime from the local CLI and Device Core using build_runtime.py. The archive contains one application release with its matching knowledge snapshot. Keep model review ZIPs private. Upload only the archive and checksum. Verify the digest independently, extract outside the web root and run the commands in the first section on a dedicated systemd host with Nginx, Node.js 24 at `/usr/bin/node` and an existing Let's Encrypt certificate. Substitute the DNS hostname. Use `update` for a new archive, `check` for HTTPS checks and `rollback` for the previous deployment. Only `public/` should be served. The read-only MCP service listens on loopback.

On Windows 10/11 x64 or ARM64, open `/install/` on your trusted HTTPS host. Select a client and an action, then run the displayed command in ordinary PowerShell. The script uses Windows curl and tar, checks the plugin digest and uses Node.js 24+ or downloads a SHA-256 pinned private runtime from nodejs.org. No system npm or PATH edits are required. Start WorkBuddy once and exit it before setup. Keep the backups in `~/.workbuddy/labplus-backups` private. The installer manages only its Skill and MCP entry, stops on conflicts and leaves trust approval to the user. Codex needs codex.exe on PATH. Restart and verify `list_boards` and CLI help. Uninstall keeps local files and runtime.

Alternatively use npx with Node.js 24+ and npm. Pass `--configure-workbuddy` after the origin for managed WorkBuddy setup or import the exported files manually after each switch. Device commands check for plugin updates at most daily. Updates are explicit. The HTTPS server is trusted, with checksums for integrity. Reinstall the global launcher separately if needed. Check firmware compatibility and obtain permission to reboot before any application update. Never use the sample port without verifying the actual device.

## 多板发布与资源

应用文件名使用小写板型、固件版本、芯片、Flash 容量、app 和 SHA-256 前 12 位。发布目录使用完整板型和版本。清单保留完整哈希、芯片修订范围及分区表摘要。当前仅接受已核对的 16 MiB 布局。应用镜像不含引导程序、分区表和模型。

在仓库根目录运行以下命令。构建目录、经审核的 CLI 目录、已发布的另一块板资料及新输出目录均由维护者指定。资源生成需要可编码 MP3 的 FFmpeg，ESP-SR 2.6.0 和前述 ESP-DL 模型目录。

```bash
python tools/labplus/release/build.py "$BUILD" "$RUNTIME" "$OUT" --companion "$PREVIOUS" --plugin-files "$PREVIOUS" --esp-sr "$ESP_SR" --esp-dl "$ESP_DL"
```

PREVIOUS 目录放入可信发布的单板固件 catalog.json、对应的应用 esp-vision.bin、知识快照 labplus.json、插件 latest.json 和该清单指定的原始 tgz。先向可信发布源核实摘要。插件原样复用，CLI 字节必须匹配。首次发布单板可省略 --companion。发布多块板时可重复传入 --companion，每个目录对应不同主控的单板清单、应用和快照。升级后验证两个板型的 list_boards、list_assets、固件检查及旧链接。部署时脚本用站点域名替换 labplus.invalid。宝塔站点需载入最新 panel-nginx.conf。

/assets/catalog.json 提供资源路径与 SHA-256。服务器保存两首原创教学短曲、语音文件和有随附许可的推理权重。ESP-SR 仅供乐鑫产品使用。其他模型保留上游下载链接，按目录核对哈希。模型不随应用更新写入设备。资源库只涉及文件下载，设备写入需另行操作。开发版本包含 dirty 标记时应保留完整版本用于测试，正式发布时从确定的源码重新构建。

## 从 GitLab 构建到审核发布

固件任务在 IDF 工作副本仍可访问时运行 `prepare.py`，核对应用、板型和分区，提取知识快照。每个任务只需传递本板的应用、固件清单和快照。GitLab 的 `labplus_knowledge_checks` 运行源码预览和中英文查询测试，`labplus_release_candidate` 汇总实际参与构建的 Labplus 板型，生成手册、离线审核页、归档和校验文件。单板任务沿用 `ESP_VISION_TEST_BOARD` 与对应的 `ESP_VISION_TEST_IDF_IMAGE`。知识内容单独变化时可先审查预览，需要完整归档时触发匹配的固件任务。构建任务没有生产部署权限。

在仓库根目录准备前述依赖，将 BUILD 和 RUNTIME 设为已有构建和运行包目录，WORK 设为仓库外的新目录。下面以 Z20 为例。其他板型重复第一条命令，输出子目录必须与板型 ID 相同。

```bash
python -B tools/labplus/release/prepare.py "$BUILD" "$WORK/inputs/LABPLUS_Z20"
python -B tools/labplus/release/build.py "$WORK/inputs" "$RUNTIME" "$WORK/output" --prepared
bash "$WORK/output/release/deploy.sh" verify
```

可用 `--baseline "$PREVIOUS_RELEASE"` 比较上一版解压后的 release 目录或 labplus.json。使用审核页导出的 `--selection "$SELECTION"` 限定已准备的板型。该筛选决定本版网站和手册内容，历史归档保留策略不变。CI 输入必须来自当前提交。需要加入旧版主控时使用原有的 `--companion` 流程。只打包确认具备分发权限的内容。

在受信任的电脑上打开输出目录里的 `review.html`，按板型核对示例、依赖、接口差异和检查提示。审核页不放在 public 中。进度按发布包保存在浏览器本地，禁用本地存储时仅在当前页面保留。存在退回项时需先解决或重新审核。全部通过后导出审核单，单独保存在非网站目录。审核单记录内容和决定，不验证审核人的身份。部署权限由服务器账号和审批流程控制。归档和审核单均须从独立可信渠道核对来源。

### 独立测试环境和正式发布

同一台 Linux 主机上使用两个不同的 HTTPS 域名。默认正式环境沿用 /opt/labplus、labplus.service 和 8787。测试环境使用 /opt/labplus-staging、labplus-staging.service 和 8788。两者的 current、previous、Nginx 配置和知识历史独立。两个进程只监听回环地址。先核对证书、站点访问控制及插件版本。仅在已核对摘要的解压目录执行以下操作，使用实际域名和审核单绝对路径。

```bash
bash deploy.sh verify
LABPLUS_ENV=staging bash deploy.sh render staging.example.org
sudo env LABPLUS_ENV=staging bash deploy.sh install staging.example.org
LABPLUS_ENV=staging bash deploy.sh check staging.example.org
sudo bash deploy.sh promote board.example.org "$APPROVAL"
bash deploy.sh check board.example.org
```

测试站已有版本时用 update 替代 install。promote 验证包清单摘要、每板快照、示例审核覆盖、测试站当前版本及 HTTPS 查询，再安装或更新正式站。保留原有直接 install/update 运维流程，这些入口不执行审核单校验。需要强制审批的站点只向发布人员开放经审核的 promote 流程。回滚用对应环境的 rollback。宝塔用户将 deploy.sh 换为 panel.sh，按 [宝塔指南](BAOTA.md) 配置两个独立站点。不得在测试包上复用正式域名。

### Review and promotion

GitLab captures per-board app images and knowledge snapshots in the firmware jobs. The candidate job checks the source commit, app identity, example dependencies and MCP queries before generating the manuals, operator console and archive. A source preview alone cannot be promoted. The commands above also work locally. Pass an earlier release or snapshot with `--baseline`, or choose a subset of prepared boards with `--selection`. Keep the offline console and its exported receipt outside the web root. Review warnings and all lessons before approval. The receipt binds decisions to the manifest, snapshots and example IDs. Operator identity and authorization are enforced externally.

Use two HTTPS hostnames on one machine. With `LABPLUS_ENV=staging`, the service, release tree and loopback port are labplus-staging, /opt/labplus-staging and 8788. Production retains labplus, /opt/labplus and 8787. Validate the archive separately, install or update staging, check its HTTPS endpoints, then use `promote` with the production hostname and absolute receipt path. Promotion requires the staging release to match. Direct install/update remain available to administrators without receipt enforcement. Roll back each environment separately. For BaoTa, include the matching panel-nginx.conf in each site and use panel.sh.
