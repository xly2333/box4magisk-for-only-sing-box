# Box4 模块 · 内置 sing-box 1.15.0-alpha.15（arm64）

产物：`box4_v5.2pre-sb1.15a15.zip`
SHA-256：`aace170c36799a5090fc424fe4c008eb4e64b4c52f76e95281e003477b81bbe3`
大小：26,776,219 字节（52 个条目，CRC 通过）

这一版与桌面那份 Windows 内核**完全对应**：桌面
`sing-box_v1.14.1-xireiki.1_windows_amd64\sing-box.exe` 实际版本为 `1.15.0-alpha.15-xireiki.1`，
SHA-256 `b5ca775a99d628eb9401ec1ac220a8a2a7fcbb300698de3a1d5007ab76f299b6`，
与上游 `v1.15.0-alpha.15-xireiki.1` 的 Windows 资产摘要逐字节一致。

## 内核来源

- Android 构建：`sing-box_v1.15.0-alpha.15-xireiki.1_android_arm64`
- 80,363,952 字节，SHA-256 `95a5bcfa3d4d1e526e1f8bae4fa0f33ccac10d0d6882742ab130359e34a90599`，
  与 GitHub 发布资产摘要一致。
- ELF64 AArch64，Go 1.27.4，`GOOS=android`、`GOARCH=arm64`。
- 上游：<https://github.com/jasmoli/sing-box/releases/tag/v1.15.0-alpha.15-xireiki.1>

## 新特性适配（相对上游 1.14 模板）

**已默认启用：**

| 项 | 版本 | 做法 |
|---|---|---|
| 新 TUN 协议栈 | 1.15 | `stack` 参数已废弃（1.17 移除）。模板里的 TUN 注释块删掉了 `"stack": "system"`，用 sing-tun 自带协议栈；`gvisor`/`mixed` 现在要 `with_gvisor` 构建标签。 |
| 缓存写缓冲 | 1.15 | 新增 1MB 写缓冲，但**自动刷盘默认关闭**。加上 `"flush_interval": "1m"`，避免被系统杀掉时丢失最多 1MB 的 fakeip/DNS 缓存。 |
| DNS 缓存持久化 | 1.14 | `store_dns: true`，重启后沿用 DNS 缓存，配合写缓冲几乎不增加写盘。 |

**未默认启用（保留为可选项）：**

- `auto_redirect`（1.15 起在安卓上完整可用，官方称性能优于 tproxy）：会改变路由方式并与 Box4 自带 tproxy 脚本冲突，需要单独模式，未放进默认配置。
- `dns_server_address` / `dns_search_domain` 规则项（1.15-alpha.8）：匹配系统/DHCP/VPN 下发的 DNS，按需再加。
- MASQUE 端点、Tailcat、HTTP/2/H3/UDP 代理、TLS 证书固定：协议/客户端能力，与默认模板无关。

**兼容性迁移（不改就起不来）：**

- `dns.fakeip` 地址类型在 1.14 移除 → 独立 `type: "fakeip"` 服务器。
- 旧式 `address: "https://…"` / `rcode://` 服务器格式在 1.14 移除 → `type` + `server`。
- `independent_cache` 在 1.14 弃用 → 删除（现为默认行为）。
- DNS 规则里的 `outbound` 项在 1.14 移除 → `route.default_domain_resolver`。
- `cache_file.store_rdrc` 在 1.14 弃用（默认模板未使用）。

## 已验证

| 检查 | 结果 |
|---|---|
| 包内内核 SHA-256 = 发布资产 | 通过 |
| 包内 `config.json` 用**桌面同版本** alpha.15 `check` | 通过 |
| 同一配置用 alpha.16 `check` | 通过 |
| 沙箱：全新安装 / 未改配置升级 / 改过配置升级 | 通过 |
| 沙箱：其他核心与用户 `box.config` 保留 | 通过 |
| `check_permission` 本地优先 / 系统回退 / 无核心 | 通过 |
| 独立 ZIP 验收（结构、CRC、路径、私有内容、ATP 指纹） | 通过 |

复验：

```cmd
"C:\Users\Administrator\tools\Python312\python.exe" -I "core-adapt-tools\sandbox_test.py" "box4-sb115a15\box4_v5.2pre-sb1.15a15.zip" "95a5bcfa3d4d1e526e1f8bae4fa0f33ccac10d0d6882742ab130359e34a90599"
"C:\Users\Administrator\tools\Python312\python.exe" -I "box4-core-handoff-20261120\tests\box4_zip_qa.py" --approve "box/sing-box/config.json=eeed26b0dbdf27218995bbed8ba28d2bb309468893bde01085d4fc82fef73f17" "box4-sb115a15\box4_v5.2pre-sb1.15a15.zip"
"%USERPROFILE%\Desktop\sing-box_v1.14.1-xireiki.1_windows_amd64\sing-box.exe" check -c "<解包后的 config.json>"
```

## 安装 / 回滚

- 安装：模块管理器里选 ZIP，装完重启（或 `box.service start`）。
- 升级安装：保留 `/data/adb/box` 下的用户配置与其他核心，只替换 `bin/sing-box` 与（未改动时）`sing-box/config.json`。
- 用户若改过配置，安装器不会覆盖，会把新模板放到 `config.json.new`；老配置里的 `stack`、`dns.fakeip` 等需要自行按上表迁移。
- 回滚：装回任一旧版 ZIP；如需连内核一起回退，手动替换 `bin/sing-box`。

## 已知边界

- **未在真机运行**：验证基于桌面同版本内核 `check` 与沙箱文件树。
- 桌面目录名仍写着 `v1.14.1`，但实际内核是 alpha.15，以 `version` 输出为准。
- 内置 ATP 脚本未改动，端口与 `PROXY_MODE` 行为不变。
- `flush_interval` 会每分钟最多刷一次盘；若更在意写盘量可改回不设置。

## 其他版本

| 包 | 内核 | SHA-256 |
|---|---|---|
| 本包 `sb1.15a15` | alpha.15（对齐桌面） | `aace170c…` |
| `sb1.15a16` | alpha.16 | `bae789be…` |
| `sb1.15a13` | alpha.13 | `0a419157…` |

## 远端存档

分支 `feat/sing-box-1.15-bundled`（`xly2333/box4magisk-for-only-sing-box`），
发布资产 <https://github.com/xly2333/box4magisk-for-only-sing-box/releases/download/sb1.15a15/box4_v5.2pre-sb1.15a15.zip>
