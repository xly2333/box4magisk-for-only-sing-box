# Box4 模块 · 内置 sing-box 1.15.0-alpha.16（arm64）

产物：`box4_v5.2pre-sb1.15a16.zip`
SHA-256：`4dd4814d3f275b1a21033e47e05d6bf71cc59e5361f293cc23ebee13c41a5ca2`
大小：26,807,937 字节（52 个条目，CRC 通过）

上一版（内核 alpha.13）：`box4_v5.2pre-sb1.15a13.zip`，SHA-256 `0a419157fb62b10f9d58667c493a7b9af99557a1d0e823e6d7328eda6b5279b3`。

远端存档（分支 `feat/sing-box-1.15-bundled`）：
<https://github.com/xly2333/box4magisk-for-only-sing-box/releases/download/sb1.15a16/box4_v5.2pre-sb1.15a16.zip>
（已回下载校验，SHA-256 与上方一致）

## 与上一版的区别

只换了内核，配置与安装逻辑保持不变。

- 内核：`box/bin/sing-box` 更新为 `v1.15.0-alpha.16-xireiki.1` 的 Android arm64 构建。
  - 80,450,960 字节，SHA-256 `3c77b0544b20b9c84f5e8741ff4f618703630dfa5d48be7a7ef076edec67a137`。
  - ELF64 AArch64，Go 1.27.4，`GOOS=android`、`GOARCH=arm64`，与 GitHub 发布资产一致。
- 默认配置未改：仍是通过 alpha.13 校验的 1.15 迁移版，已在 alpha.16 上重新 `check` 通过。
- 安装器、`box.service` 核心优先级、`module.prop` 版本串沿用上一版（`v5.2pre-sb1.15a16`，`versionCode` 仍为 `2025010509`）。

## 已验证

| 检查 | 结果 |
|---|---|
| 包内内核 SHA-256 = 发布资产 | 通过 |
| 包内 `config.json` 用 `1.15.0-alpha.16`（Windows 同版本，revision `3787001…`）`check` | 通过 |
| 沙箱：全新安装 / 未改配置升级 / 改过配置升级 | 通过 |
| 沙箱：其他核心与用户 `box.config` 保留 | 通过 |
| `check_permission` 本地优先 / 系统回退 / 无核心 | 通过 |
| 独立 ZIP 验收（结构、CRC、路径、私有内容、ATP 指纹） | 通过 |
| 相对上一版差异 | 仅 `box/bin/sing-box`、`module.prop` 两处 |

复验：

```cmd
"C:\Users\Administrator\tools\Python312\python.exe" -I "core-adapt-tools\sandbox_test.py" "box4-sb116\box4_v5.2pre-sb1.15a16.zip" "3c77b0544b20b9c84f5e8741ff4f618703630dfa5d48be7a7ef076edec67a137"
"C:\Users\Administrator\tools\Python312\python.exe" -I "box4-core-handoff-20261120\tests\box4_zip_qa.py" --approve "box/sing-box/config.json=042e6d8300fc92db161ecc8003c30119654dee84a86a0fbadd766ba0c1e38aa3" "box4-sb116\box4_v5.2pre-sb1.15a16.zip"
"core-dl\sing-box_v1.15.0-alpha.16-xireiki.1_windows_amd64.exe" check -c "<解包后的 config.json>"
```

## 安装 / 回滚

- 安装：模块管理器里选 ZIP，装完重启（或 `box.service start`）。
- 升级安装：保留 `/data/adb/box` 下的用户配置与其他核心，只替换 `bin/sing-box` 与（未改动时）`sing-box/config.json`。
- 回滚：装回 alpha.13 版 ZIP 即可；如需连内核一起回退，手动替换 `bin/sing-box`。

## 已知边界

- **未在真机运行**：验证基于桌面同版本内核 `check` 与沙箱文件树。
- alpha.16 的发布说明是“同步上游 v1.15.0-alpha.15”，其 revision 与桌面 alpha.15（`6a44fb0c…`）不同，属同代不同构建。
- 内置 ATP 脚本未改动，端口与 `PROXY_MODE` 行为不变。
- `experimental.cache_file.store_fakeip` 保持开启；未启用 `flush_interval`。
