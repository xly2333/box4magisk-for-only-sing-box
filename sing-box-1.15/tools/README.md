# 工具说明

这些脚本是构建 `dist/box4_v5.2pre-sb1.15a13.zip` 时实际使用的版本，保留供复现与审计。

| 脚本 | 作用 |
|---|---|
| `migrate_dns.py` | 把 Box4 默认 `box/sing-box/config.json` 从旧 DNS 服务器写法迁移到 sing-box 1.15 格式（https / fakeip / predefined / default_domain_resolver，删除 `dns.fakeip` 与 `independent_cache`）。 |
| `build_box4_sb115.py` | 以 `box4_v5.2pre.zip` 为基线，替换配置与两个脚本、写入 `box/bin/sing-box` 与 `config.json.legacy`、更新 `module.prop`，产出最终 ZIP。 |
| `sandbox_test.py` | 用 MinGit 的 `sh` 在临时假 `/data/adb` 目录里跑安装器：全新安装、升级（默认配置未改/已改）、其他核心与用户配置保留、核心优先级。 |
| `box4_zip_qa.py` | 只读 ZIP 验收：CRC、路径穿越、模块元数据、安装入口、webroot 引用、ATP 脚本指纹、私有内容。 |
| `make_sums.py` | 生成交付目录的 `SHA256SUMS.txt`。 |

## 依赖的外部输入

- 基线模块：`box4_v5.2pre.zip`（上一轮 WebUI 生命周期修复 + ATP 日志修复版），SHA-256 `22b3553f602b4f6f53fb0ecc4c8a11b062ac2885d9a481ca429c509b4f1dd32a`。
- Android 内核：`sing-box_v1.15.0-alpha.13-xireiki.1_android_arm64`，SHA-256 `b3a2f0c6921234a3671f833441450f4b0b121e0e39cf227f02fe50e3cba8d600`，来自 <https://github.com/jasmoli/sing-box/releases> 同名资产。仓库不重复存放该二进制，它已包含在 `dist/` 的 ZIP 内。

## 路径假设

脚本里的输入输出路径写死为构建机上的工作目录（Windows）。换机器时修改各脚本顶部的常量即可；`sandbox_test.py` 还需要 MinGit 的 `sh.exe`。
