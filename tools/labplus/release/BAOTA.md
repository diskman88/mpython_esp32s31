# Labplus · 阿里云宝塔 Linux 部署

适用于有 systemd 的 Linux 主机、宝塔 Nginx 和一个专用的 HTTPS 站点。本页以 `board.example.org` 举例。不要直接照用示例域名。使用公网 IPv4 时，把示例域名替换为该 IP，确认默认 HTTPS 站点提供覆盖该 IP 的有效证书并可自动续签。后台只在本机 8787 提供 MCP，不需要开放这个端口。服务器不会读取用户的 USB 串口。固件下载后由用户电脑上的设备工具执行更新。

## 1. 还没有域名时，先做这三步

1. 在宝塔「终端」执行以下只读检查，确认系统、权限和 Nginx。使用受支持的 Linux 发行版，建议 systemd 版本至少 240。已有 Apache、OpenResty、反向代理站点或容器面板时，先核对兼容性。不要为本项目卸载原站环境。

   ```bash
   cat /etc/os-release
   id -u
   systemctl --version | head -1
   ls -l /www/server/nginx/sbin/nginx
   ```

2. 在「软件商店」确认已装 Nginx。在「网站 → Node 项目 → Node 版本管理器」安装 Node.js 24。无需 MySQL、PHP 或新建 Node 项目。服务由 systemd 启动。不要在截图或聊天中发送密码、密钥、面板完整登录链接或访问令牌。
3. 在「文件」里新建 `/www/labplus-upload/rc1`，仅管理员可写。上传本机生成的一个 `.tar.gz` 和同名 `.tar.gz.sha256`。不要把上传包、模型核对包、源码或私钥放进网站根目录。在终端运行以下命令。只对自己构建且哈希与电脑端一致的包解压，目录内只放一版。

```bash
cd /www/labplus-upload/rc1
sha256sum -c labplus_*-*.tar.gz.sha256 &&
  tar -xzf labplus_*-*.tar.gz &&
  cd release &&
  bash panel.sh verify
```

外层校验会显示 `OK`。内部 verify 成功时默认静默，可使用 `bash panel.sh verify && echo PACKAGE_OK` 确认。域名未定时先停在这里。当前下载清单含占位域名，安装时会替换。后台脚本不替你购买域名、开公网端口或申请证书。

## 2. 准备专用域名和 HTTPS

在阿里云控制台确认地域、产品类型和公网 IP。将自己的子域名添加 A 记录，指向公网 IPv4。仅使用中国香港或其他境外服务器提供服务时，阿里云通常不要求中国内地 ICP 备案。若以后接入内地节点或加速服务，需重新核实接入要求。

- ECS 在安全组检查 TCP 80、443，轻量应用服务器在防火墙检查这两个端口。宝塔「安全」或系统防火墙也要允许所需流量。面板与 SSH 限定可信管理来源，8787 不开放公网。
- 在宝塔「网站 → 添加站点」绑定专用子域名，选择纯静态，不开数据库和 FTP。保留新站点默认空目录。进入该网站的「SSL」申请或部署有效证书，确认 HTTPS 可用后打开强制 HTTPS。这里使用网站证书。
- 启用后网站、知识库和固件可供访问。若仅限同事使用，先在网关或防火墙限制访问范围，并选择合适的证书验证方式。

## 3. 安装后台和接入网站

用管理员在宝塔「终端」执行，`id -u` 输出 0 时直接运行。普通账号需有 sudo 权限，在安装命令前加 sudo。若仅在终端临时运行过 MCP，确认进程后先在原终端按 Ctrl+C 释放 8787，再首次 install。已安装 labplus.service 时使用下一节的 update。同一站点的测试 HTTP 端口不能替代正式 HTTPS。

```bash
cd /www/labplus-upload/rc1/release
bash panel.sh install board.example.org
```

脚本将文件装到 `/opt/labplus/releases`，设置 `/opt/labplus/current`，并创建 `labplus.service`。看到 `Local MCP ready` 后，在宝塔该站点的「设置 → 配置文件」备份配置，找到 HTTPS 的 `server { ... }`，在块内、其他 `location` 块外单独添加下面一行。若已有重复的 `location = /` 或同名路径，先处理冲突。不要覆盖原有证书或 ACME 验证配置。

```nginx
include /opt/labplus/current/panel-nginx.conf;
```

在宝塔保存配置并检查 Nginx 是否重载成功。脚本不重写宝塔站点。检查时使用实际域名。

```bash
bash panel.sh check board.example.org && echo HTTPS_OK
```

确认输出 `HTTPS_OK`，再用自己电脑的浏览器打开 `https://board.example.org/wiki/`、`https://board.example.org/docs/` 和 `https://board.example.org/install/`。服务器本机检查不能替代公网 DNS、防火墙和外部连通性测试。MCP 入口为 `https://board.example.org/mcp`，浏览器地址栏 GET 返回 405 属正常行为。确认新站点可用后关闭临时服务和测试端口。

Windows 10/11 用户从 `/install/` 选择 WorkBuddy 或 Codex，按页面操作即可，无需预装 Node.js 或 npm。首次使用先启动一次 WorkBuddy，再从托盘退出。安装器自动配置 Skill 和 MCP，重启后由用户确认信任。Codex 需能在终端运行 codex.exe。详细维护步骤见 README.md。已有 Node.js 24+ 和 npm 的用户也可使用下面的命令。

```bash
npx -y --ignore-scripts https://board.example.org/plugin/labplus-plugin-0.2.2.tgz install workbuddy --base-url https://board.example.org --configure-workbuddy
```

## 4. 更新与定位问题

每次新版上传到新的空目录，重复校验与解压。进入新版 `release` 后执行下列命令。若 Nginx 片段有更新，在宝塔重新加载 Nginx。不要把普通 Linux 安装脚本与面板入口混用。

```bash
bash panel.sh update board.example.org
bash panel.sh check board.example.org
```

若需退回上个已安装版本，执行 `bash panel.sh rollback board.example.org`，重载网站配置并再次运行 check。仅切换服务器文件与知识库，不改写用户设备。后台起不来时，查看 `systemctl status labplus --no-pager` 和 `journalctl -u labplus -n 30 --no-pager`。检查 Node.js 版本、路径权限和 8787 是否被占用。不要把完整日志中的敏感信息发到公开位置。

参考 [宝塔建站](https://docs.bt.cn/getting-started/create-web)、[Node 版本管理](https://docs.bt.cn/user-guide/site/nodejs/)、[网站 SSL](https://docs.bt.cn/user-guide/site/php/site-config/ssl/)、[阿里云域名解析](https://help.aliyun.com/zh/dns/pubz-add-website-parsing)、[ICP备案](https://help.aliyun.com/zh/icp-filing/basic-icp-service/support/for-the-record-process-faq)、[ECS 安全组](https://help.aliyun.com/zh/ecs/user-guide/start-using-security-groups)、[轻量服务器防火墙](https://help.aliyun.com/zh/simple-application-server/user-guide/manage-the-firewall-of-a-server)。

## 5. 独立测试站

先创建独立的测试 HTTPS 站点并限制访问范围。测试站使用 `LABPLUS_ENV=staging bash panel.sh install staging.example.org`，在测试站的 server 块中加入 `include /opt/labplus-staging/current/panel-nginx.conf;`。在宝塔重载 Nginx 后运行 `LABPLUS_ENV=staging bash panel.sh check staging.example.org`。测试站的 update 和 rollback 同样显式指定 LABPLUS_ENV。测试服务名是 labplus-staging，本机端口是 8788。

按[审核发布流程](README.md#独立测试环境和正式发布)检查同一包后，用 `bash panel.sh promote board.example.org "$APPROVAL"` 切换正式站。首次安装正式站仍需完成第 3 节的正式站 include、重载及检查。审核单使用绝对路径，保存在两个站点之外。
