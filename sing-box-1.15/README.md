# Box4 + sing-box 1.15.0-alpha.15 · r2 · arm64

包：`box4_v5.2pre-sb1.15a15-r2.zip`

SHA-256：`51e7a9d8608e2ca334e4ef73de5a0f26a7eb80507d655c7c51aeefadffcebadb`
模块版本：`v5.2pre-sb1.15a15-r2`，`versionCode=2026120515`。

## 内核来源

内置 Android ARM64 文件 `sing-box_v1.15.0-alpha.15-xireiki.1_android_arm64`，SHA-256 `95a5bcfa3d4d1e526e1f8bae4fa0f33ccac10d0d6882742ab130359e34a90599`。与桌面 Windows 内核版本、revision `6a44fb0c37c96a62040ec673149ad460d8f9845b` 对应。

## 默认配置与 1.15 适配

- 实际启用仍是 `mixed-in` + `tproxy-in`，Box4 ATP 默认路径不变。
- TUN inbound 仍在注释中。注释示例已修复 JSON 逗号并移除 1.15 已废弃的 `stack` 参数；如果用户自行启用，sing-box 使用 sing-tun 内置协议栈。这不代表默认启动 TUN。
- 增加 `cache_file.store_dns: true`；设置 `flush_interval: "1m"` 定时刷写持久缓存，缩短缓存未写入磁盘的时间窗口，但不保证突然断电/终止时零丢失，也未测量磁盘写入量。
- 兼容迁移：旧式 DNS HTTPS/rcode 写法、`dns.fakeip`、`independent_cache`、DNS 规则 `outbound` 项已按新版格式迁移。
- `auto_redirect` 未接入：它需协调 Box4 ATP 拦截、服务脚本维护的 TUN 转发规则以及启动/停止/网络切换全生命周期；仅改配置不足以安全替代当前路径。其他新协议或匹配项也未默认配置。

## 安装器与升级

**安装/升级前**：在 root shell 停止 ATP，再停止服务。沿用本模块支持的命令：

```sh
/data/adb/box/scripts/box.tproxy stop -d /data/adb/box/scripts --verbose
/data/adb/box/scripts/box.service stop
```

如果模块被网络监听逻辑拉起，应先通过模块管理器禁用模块，确认停止命令完成后再安装；不要仅凭 PID 文件已删除认定核心已退出。安装器会预检 Android ARM64，并在更新前后检查 `sing-box` 进程；检测到核心运行就中止。安装期间保持 Box4/ATP 和核心停止。

安装器将核心先拷贝到目标目录临时文件，再做同文件系统重命名；升级会保存成功升级前的 `bin/sing-box.previous`、`sing-box/config.json.previous`、`scripts/box.config.previous` 与被替换服务脚本的 `.previous`。核心配置与脚本的重命名逐文件进行，**不是跨所有文件的断电事务**。

未改过且与旧默认配置逐字节相同的 JSON 会迁移；用户改过的 `config.json` 原样保留，新模板写入 `config.json.new`（已有 `.new` 先另存 `.new.previous`）。`box.config` 通过追加原始用户 shell 文本保留条件、重复项和赋值顺序，不再按行去重。

回退是手动的：保持服务停用；对需要恢复的文件，把对应 `.previous` 先复制到目标旁的临时文件，再调整模式并重命名覆盖；核心和匹配的 JSON 必须一起回退。若安装器失败，请查看错误并保持 Box4/ATP 停止；测试覆盖了复制、备份、重命名等失败注入，但不覆盖断电、SELinux 或真实设备环境。

## 验证范围

- 包内 ARM64 内核 SHA-256、ZIP CRC/路径/元数据/ATP 指纹验收通过。
- 包内完整配置由桌面 alpha.15 Windows 内核 `check` 通过。
- TUN 注释示例被单独抽取并配最小 direct route，由 alpha.15 Windows 内核 `check` 通过；此检查不启动 TUN 接口。
- 安装器：fresh、旧默认迁移、自定义配置保留、`.new` 备份、shell 覆盖语义、手动回退、ABI/运行中进程/BOOTMODE 预检和多种失败注入通过。
- **没有在 Android 真机执行安装或流量测试**；MinGit shell/权限 stub 只验证控制流，不验证 Android 所有权、SELinux、watchdog 竞争或断电恢复。

当前 r2 下载与源代码：

- 发布页：<https://github.com/xly2333/box4magisk-for-only-sing-box/releases/tag/sb1.15a15-r2>
- 文件：<https://github.com/xly2333/box4magisk-for-only-sing-box/releases/download/sb1.15a15-r2/box4_v5.2pre-sb1.15a15-r2.zip>
- 分支：<https://github.com/xly2333/box4magisk-for-only-sing-box/tree/feat/sing-box-1.15-bundled>
