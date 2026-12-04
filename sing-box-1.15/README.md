# Box4 模块 · 内置 sing-box 1.15.0-alpha.15（arm64）

产物：`box4_v5.2pre-sb1.15a15.zip`
SHA-256：`b5c57d01ad1beee72ec01172e0bb6b0db59456f5a91afe417369fcec71eb1836`
大小：26,776,220 字节（52 个条目，CRC 通过）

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

## 与其他版本的关系

| 包 | 内核 | SHA-256 |
|---|---|---|
| 本包 `sb1.15a15` | alpha.15 | `b5c57d01…` |
| `sb1.15a16` | alpha.16（上游更新的一版） | `4dd4814d…` |
| `sb1.15a13` | alpha.13 | `0a419157…` |

配置与安装逻辑在三者中一致，仅内核不同。

## 已验证

| 检查 | 结果 |
|---|---|
| 包内内核 SHA-256 = 发布资产 | 通过 |
| 包内 `config.json` 用**桌面同版本** alpha.15 `check` | 通过 |
| 沙箱：全新安装 / 未改配置升级 / 改过配置升级 | 通过 |
| 沙箱：其他核心与用户 `box.config` 保留 | 通过 |
| `check_permission` 本地优先 / 系统回退 / 无核心 | 通过 |
| 独立 ZIP 验收（结构、CRC、路径、私有内容、ATP 指纹） | 通过 |

复验：

```cmd
"C:\Users\Administrator\tools\Python312\python.exe" -I "core-adapt-tools\sandbox_test.py" "box4-sb115a15\box4_v5.2pre-sb1.15a15.zip" "95a5bcfa3d4d1e526e1f8bae4fa0f33ccac10d0d6882742ab130359e34a90599"
"C:\Users\Administrator\tools\Python312\python.exe" -I "box4-core-handoff-20261120\tests\box4_zip_qa.py" --approve "box/sing-box/config.json=042e6d8300fc92db161ecc8003c30119654dee84a86a0fbadd766ba0c1e38aa3" "box4-sb115a15\box4_v5.2pre-sb1.15a15.zip"
"%USERPROFILE%\Desktop\sing-box_v1.14.1-xireiki.1_windows_amd64\sing-box.exe" check -c "<解包后的 config.json>"
```

## 安装 / 回滚

- 安装：模块管理器里选 ZIP，装完重启（或 `box.service start`）。
- 升级安装：保留 `/data/adb/box` 下的用户配置与其他核心，只替换 `bin/sing-box` 与（未改动时）`sing-box/config.json`。
- 回滚：装回任一旧版 ZIP；如需连内核一起回退，手动替换 `bin/sing-box`。

## 已知边界

- **未在真机运行**：验证基于桌面同版本内核 `check` 与沙箱文件树。
- 桌面目录名仍写着 `v1.14.1`，但实际内核是 alpha.15，以 `version` 输出为准。
- 内置 ATP 脚本未改动，端口与 `PROXY_MODE` 行为不变。
- `experimental.cache_file.store_fakeip` 保持开启；未启用 `flush_interval`。

## 远端存档

分支 `feat/sing-box-1.15-bundled`（`xly2333/box4magisk-for-only-sing-box`），
发布资产 <https://github.com/xly2333/box4magisk-for-only-sing-box/releases/download/sb1.15a15/box4_v5.2pre-sb1.15a15.zip>
