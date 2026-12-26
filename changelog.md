## box4 更新日志

### v5.2-core-r5
- 透明代理规则或路由安装失败时回滚，清理失败保留快照供重试。切换 Core 模式时隔离旧快照，重复启动失败时保留已运行的核心。
- 统一校验代理模式，按进程启动时间核验核心和网络事件锁，独立检查 IPv6 链。按应用代理额外等待 packages.list，试运行不写文件。
- 升级时仅给 r3 默认 IPv6 绕过列表补入 Tailscale 网段。WebUI 按序处理原子发布的请求，停止时取消待启动项，等待超时报错。

### v5.2-core-r4
- 开机等待解锁和包列表各有 120 秒上限。核心未就绪时返回失败并恢复私有 DNS，开机、模块启用、网络切换和 WebUI 启动代理失败时均回滚核心。
- 停止前核对 PID 与可执行文件路径，先发 `SIGTERM`，最多等待 5 秒，仍属于原核心才发 `SIGKILL`。私有 DNS 同步恢复仅接受 `off`、`opportunistic`、`hostname`，写入失败保留原值供重试。
- 网络事件并发加锁、回收失效锁，IPv4 和 IPv6 都先用 `-C` 查重。Core 模式跳过网络事件，切换时按快照或残余链所在表清理，保留一加 Android 16 原有守卫。
- 新增 Tailscale IPv6 `fd7a:115c:a1e0::/48` 默认绕过，命令行 `--dry-run` 优先于配置中的 `DRY_RUN=0`。升级保留原 `tproxy.conf`，已有自定义列表的用户可对照 `tproxy.conf.default` 手动合并。
- 修复升级后核心名称与可执行文件、PID 路径不一致的问题。备份失败时中止安装，私有 DNS 恢复失败时停止或重启命令返回非零。
- WebUI 请求写完后再处理，补齐安装路径引号和旧版 KernelSU 启动脚本卸载清理。发布包校验值见同目录 `SHA256SUMS.txt`。

### v5.2-core-r3
- 修复 `box.service` 空函数 POSIX 语法错误，合入脚本 `0755` 权限保护与 `sb-edit` 暂存二进制联动重启，收窄 3 天旧 `.log` 清理目录范围（不误扫 `backup-*` 与 `sbedit/`）
- 修复 `box.service` `ping_fix()` IPv6 协议误写 `-p icmp`（改为 `icmpv6`），按 `ip6tables -t nat` 可用性门控且 `PROXY_MODE=3` 下跳过插入 `nat` 规则
- 适配 Android 16 / 6.12 内核（4K/16K）与 eBPF 模式：`start_bin` 增加 `ulimit -l unlimited`；`wait_bin_listen` 补齐 `PROXY_MODE=3` BPF/socket 快速就绪与进程早退检测；`box.webui` / `box.tproxy` 补齐 `/sys/module/`（`ip6table_nat` / `xt_REDIRECT` 等）兜底与 eBPF 能力体检
- 修复 `box4_service.sh` 与 `ctr.utils` 的非 POSIX `&>` 重定向、`ctr.utils` `getNowOutbound()` 漏 `return`、`ctr.inotify` 顶层 `return`（改为 `exit 0`）
- 修复 `box.tproxy` `save_runtime_config()` 缺引号与绕过接口日志变量笔误；`customize.sh` 升级时保留 `sb-edit` 与 `ctl.sh` 可执行权限

### v5.2-core-r2
- 同步 `AndroidTProxyShell` v26.06.07（`#11`–`#18`）并保留 `PROXY_MODE=3` Core/eBPF 加固与 `#154`

### v5.2
- 重构 tproxy 逻辑

### v5.1
- 改进本机 IP 防回环规则插入方式
- 更新 sing-box 核心示例配置
- 默认透明代理 USB 网络共享
- 默认 mihomo 使用与 clash 相同的 DNS 劫持

### v5.0
- 添加动态防回环规则插入支持
- 优化本机 IP 获取
- 修复 sing-box 的 Tun 热点分享
- 更新 mihomo 核心示例配置
  - 使用 mrs 以降低启动内存
  - dns 部分改进

### v4.9
- 添加 APatch 支持(实验性)
- 添加 Hysteria 核心支持
- 添加 mihomo 独立于 clash 支持
- 修复透明代理开机无网络
- 修复部分核心 Tun 模式下的热点分享
- 撤销本机公网透明代理防回环

### v4.8
- 修复 APP 不存在时 UID 计算错误
- 修复 fakeip ICMP
- 修复进程/包名嗅探
- 修复本机公网透明代理回环

### v4.7
- 修复 APP 黑白名单匹配与 UID 计算
- 修复 v2fly/xray 核心 geo* 文件位置错误
- 修复 Clash.Meta 配置中的拼写错误
- 支持 GID 黑白名单

### v4.6
- 修复白名单未生效的错误
- 修复 Magisk 控制启停时黑白名单未获取的错误
- 更新部分核心示例配置
  - 修复 Clash.Meta 配置中的拼写错误
  - sing-box 使用 any 出站规则匹配出站服务器域名解析

### v4.5
- 添加 Box 核心 CPU 使用率显示
- 添加 KernelSU 安装支持
- 更新部分核心示例配置
  - Clash.Meta 的 DNS / 策略组配置
  - sing-box 的 fakedns / Proxy Providers 配置

### v4.4
- 修复因包名重复导致的 UID 错误
- 修复白名单 clash DNS 流量重定向
- 添加 xray 透明代理配置示例
- 移除路由表禁用 IPv6
- 优化 Box 服务启动脚本
  - 添加 Box 内核内存占用显示
  - 添加 Box 内核运行时间显示
  - 添加 Magisk Busybox 至 PATH
  - 增强 Box 服务存活检查

### v4.3
- 修复黑白名单打印错误
- 添加部分日志输出

### v4.2
- 修复初次安装环境缺失无法启动的错误
- 添加初次安装免重启可使用 Magisk Manager 启停控制
- 优化 libcap 使用时机
  - 增强 Box 用户用户组合法性检查
  - 添加 libcap 使用前判断

### v4.1
- 修复日志打印，重定向输出时不再输出颜色
- 修复透明代理前 Box 服务检查
- 修复 Magisk Manager 启停控制
- 添加通过路由表禁用 IPv6
- 添加启用/禁用 IPv6 命令参数
- 添加白名单默认透明代理 DNS

### v4.0
- 支持启动时检测本地 IP 并绕过透明代理
- 修复日志打印错误
- 修复 Box 用户检查
- 添加日志颜色输出

### v3.9
- 支持安卓多用户黑白名单
- 移除默认 libcap 安装
- 优化安装脚本
  - 备份用户 Box 服务配置
  - 增量更新用户 Box 服务配置

### v3.8
- 修复自定义用户用户组获取
- 修复 Magisk Manager 无法禁用透明代理的错误

### v3.7
- 支持自定义用户用户组启动 Box 服务
- 支持可选代理 USB 网络共享
- 修复 clash DNS 拦截
- 默认删除三天前日志

### v3.6
- 支持 IPv6 tproxy 透明代理
- 修复 Magisk Manager 更新日志显示错误
- 优化 box.config 配置定义
  - `network_mode` 改为 `proxy_method`

### v3.5
- 修复 TUN 设备检查
- 修复模块安装脚本

### v3.4
- 支持 Magisk 模块在线更新
- 修复 shell 解释器兼容
- 修复模块安装脚本

### v3.3
- 修复非 TUN 模式的启动
- 优化 Box 服务启动脚本
  - if 改为 case

### v3.2
- 修复 TUN 模式的热点代理

### v3.1
- 修复 DNS 拦截错误

### v3.0
- 支持透明代理黑白名单
- 支持仅启动核心模式（用来支持 TUN）
- 支持 REDIRECT 透明代理（可与 TUN 共用即混合模式代理）
- 修复内核状态与权限检查
- 修复局域网 DNS 拦截
- 添加 TPROXY 兼容性检查
- 添加 clash 内核日志
- 添加 Magisk Lite 版本适配
- 添加 README.md
- 添加模块构建脚本并使用 GitHub Action 自动发布版本
- 更新防回环规则
- 更新配置示例

### v2.0
- 支持开机启动，Magisk Manager 管理服务启停
- ~~支持 yq 修改用户配置~~
- 支持 sing-box，clash，xray，v2fly 的 TPROXY 透明代理
- 支持可选代理 WiFi 或热点
- 添加 sing-box，clash 透明代理配置示例
- 默认禁用 IPv6
- 初始版本