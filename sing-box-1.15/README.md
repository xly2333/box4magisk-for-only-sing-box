# Box4 模块 · 内置 sing-box 1.15.0-alpha.13（arm64）

产物：`box4_v5.2pre-sb1.15a13.zip`
SHA-256：`0a419157fb62b10f9d58667c493a7b9af99557a1d0e823e6d7328eda6b5279b3`
大小：25,927,836 字节（52 个条目，CRC 通过）

下载（GitHub 发布资产，已回下载校验哈希一致）：
<https://github.com/xly2333/box4magisk-for-only-sing-box/releases/download/sb1.15a13/box4_v5.2pre-sb1.15a13.zip>

## 这版做了什么

在上一版 Box4（WebUI 生命周期修复 + 内置 ATP 日志修复）基础上：

1. **随包附带内核**：`box/bin/sing-box` = 用户提供的 Android arm64 内核。
   - SHA-256 `b3a2f0c6921234a3671f833441450f4b0b121e0e39cf227f02fe50e3cba8d600`，77,347,440 字节，与发行页同名资产一致。
2. **默认配置迁移到 1.15 格式**（`box/sing-box/config.json`）：
   - `address: "https://…"` → `type: "https"` + `server`；
   - `address: "fakeip"` → `type: "fakeip"` + 原 `198.18.0.0/15`、`fc00::/18`；
   - 旧 `rcode://success` 屏蔽服务器 → DNS 规则 `action: "predefined"` + `rcode: "NOERROR"`；
   - DNS 规则 `outbound: "any"` → `route.default_domain_resolver: "ali"`；
   - 删除 1.14 起移除的 `dns.fakeip` 与已弃用的 `independent_cache`。
3. **修复升级不装核心**：上游 `customize.sh` 在 `/data/adb/box` 已存在时只刷新 `box/scripts`，随包核心与配置永远不落地。现在升级时会：
   - 安装 `box/bin/sing-box`（只覆盖同名文件，其他核心如 mihomo 不动）；
   - 若设备上的 `sing-box/config.json` 与旧默认模板逐字节相同，自动换成新模板；
   - 若用户改过配置，保留原文件，另放 `/data/adb/box/sing-box/config.json.new` 供对照。
4. **修复系统核心抢占**：`box/scripts/box.service` 的 `check_permission()` 原本优先使用 `/system/bin/sing-box` 并改写 `bin_path`，导致随包核心被无视。现在优先使用 `${box_path}/bin/${bin_name}`，只有本地没有该文件时才回退到 `/system/bin`。
5. `module.prop` 版本串改为 `v5.2pre-sb1.15a13`，`versionCode` 保持 `2025010509`（避免挡住后续上游更新）。

内置 ATP 脚本 `box/scripts/box.tproxy` **未改动**：它与独立 `tproxy.sh` 版本不同但接口兼容，升级内核不要求同步，整体替换会改变 `PROXY_MODE=core` 和 `--dry-run` 行为。

## 验证结果

| 检查 | 结果 |
|---|---|
| 包内内核 SHA-256 与用户附件一致 | 通过 |
| 包内 `config.json` 用 `sing-box 1.15.0-alpha.13`（Windows 同版本构建，revision `50f919e4…`）`check` | 通过 |
| 安装器沙箱：全新安装 | 通过（核心、迁移配置、脚本均落地） |
| 安装器沙箱：升级 + 未改默认配置 | 通过（配置自动迁移） |
| 安装器沙箱：升级 + 用户改过配置 | 通过（保留用户配置并生成 `.new`） |
| 沙箱：升级保留其他核心（mihomo）与用户 `box.config` | 通过 |
| `check_permission` 三种情形（本地核心优先 / 系统回退 / 无核心） | 通过 |
| 独立 ZIP 验收（结构、CRC、路径、私有内容、ATP 指纹） | 通过 |
| 相对上一版的差异 | 仅 4 改 2 增，其余 31 个文件逐字节一致 |

复验命令：

```cmd
"C:\Users\Administrator\tools\Python312\python.exe" -I "C:\Users\Administrator\.zcode\workspace\draft-914caca9-406b-4836-82ca-d1b7ef8461c4\box4-core-handoff-20261120\tests\box4_zip_qa.py" --approve "box/sing-box/config.json=042e6d8300fc92db161ecc8003c30119654dee84a86a0fbadd766ba0c1e38aa3" "box4-sb115\box4_v5.2pre-sb1.15a13.zip"
"C:\Users\Administrator\tools\Python312\python.exe" -I "core-adapt-tools\sandbox_test.py"
"C:\Users\Administrator\Downloads\64Gram Desktop\sing-box_v1.15.0-alpha.13-xireiki.1_windows_amd64.exe" check -c "<解包后的 config.json>"
```

## 安装 / 回滚

- 安装：KernelSU / Magisk / APatch 管理器里选择本 ZIP，安装后重启（或执行 `box.service start`）。
- 升级安装：会保留 `/data/adb/box` 下用户配置与其他核心；被替换的只有 `bin/sing-box` 和（未改动时）`sing-box/config.json`。
- 回滚：重装上一版 `box4_v5.2pre.zip`（SHA-256 `22b3553f…`）即可，`box/bin/sing-box` 会保留新版内核，如需一并回退请手动替换。
- 若 WebUI 里点过“更新内核”，会覆盖 `bin/sing-box`，属于预期行为。

## 已知边界

- **未在真机运行**：所有验证均在桌面同版本内核 `check` 与沙箱文件树完成，没有刷机测试。
- 附件是 `1.15.0-alpha.13`，校验用的是同 revision 的 Windows 构建；桌面另存有 `alpha.15`，未用于本包验证。
- 升级时的“未改动默认配置”判定依赖 `cmp`；设备上若缺少 `cmp`，会保守地保留用户配置并生成 `.new`。
- `experimental.cache_file.store_fakeip` 保持开启；1.15 新增的 `flush_interval` 未启用（避免移动端额外写盘）。
- 该包不改动 ATP 的网络规则、端口与 `PROXY_MODE` 行为。

## 相关文件

- 构建脚本：`core-adapt-tools/build_box4_sb115.py`
- 配置迁移：`core-adapt-tools/migrate_dns.py`
- 沙箱测试：`core-adapt-tools/sandbox_test.py`
- 迁移后配置：`core-adapt-work/config-migrated.json`
- 上一版基线：`box4-core-handoff-20261120/packages/box4_v5.2pre.zip`
