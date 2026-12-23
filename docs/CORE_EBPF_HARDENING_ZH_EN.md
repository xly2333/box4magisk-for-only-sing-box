# Box4Magisk Core / eBPF & HyperOS Hardening Notes (中英双文说明)

> Upstream fork: `CHIZI-0618/box4magisk` → `xly2333/box4magisk-for-only-sing-box`  
> Branches: `main`, `feat/core-ebpf-hyperos-hardening`

## 中文说明

本次在保留原有 `box4` 使用体验与订阅凭据零泄露的前提下，对脚本与 WebUI 做了以下加固：

1. **`PROXY_MODE=3` (Core / eBPF / TUN) 支持与残余链清理**：
   - `box/scripts/tproxy.conf` 补充 `PROXY_MODE=3` 说明，并将默认 `100.0.0.0/8` 拆分为 `100.0.0.0/10` + `100.128.0.0/9`，避免吞掉 Tailscale `100.64.0.0/10` 流量。
   - `box/scripts/box.tproxy` 在 `start` / `stop` / `restart` 切入或退出 Core 模式时自动检测并清理残余 `PROXY_PREROUTING` 与 `runtime_tproxy.conf`。
2. **小米 HyperOS 防火墙保护与日志/防环加固**：
   - `box/scripts/box.service` 的 `oneplus_a16_fix()` 先检查 `fw_OUTPUT_oplus_dns` 是否存在，避免误清空非一加 ROM（如 HyperOS / AOSP）的 `fw_INPUT` / `fw_OUTPUT` 原生联网控制规则；活跃核心日志超过 2 MiB 时自动保留最后 500 行；`ping_fix` 增加 `-C` 查重；无 `tun0` 时跳过热点转发等待。
   - `box/scripts/net.inotify` 在 `PROXY_MODE=3` 下直接短路，防环规则插入前执行 `iptables -C` 去重。
3. **WebUI 状态与模式同步**：
   - `box/scripts/box.webui` 与 `webui/src/features/dashboard/components/DashboardPage.tsx` 新增 `CORE (eBPF/TUN)` (`3`) 选项，并在 Core 模式下按内核存活状态回报运行状态，同时修复多行 `check.log` JSON 转义。
4. **Android 16 / 6.12 内核与 POSIX 健壮性加固（`v5.2-core-r3`）**：
   - `box/scripts/box.service`：修复空函数 POSIX 语法、收窄过期日志清理目录、修正 `ping_fix()` IPv6 `-p icmpv6` 与 `ip6tables -t nat` / `PROXY_MODE=3` 门控、补充 `ulimit -l unlimited`、`wait_bin_listen` eBPF 快速就绪与进程秒崩检测、合入 `0755` 权限与 `sb-edit` 联动重启。
   - `box/scripts/box.webui` & `box/scripts/box.tproxy`：补齐 `/sys/module/` 兜底（含 `ip6table_nat` / `xt_REDIRECT`）与 `cmd_capabilities` eBPF（`CGROUP_BPF`/`NETFILTER_BPF_LINK`/`cgroup2`）体检；修复 `save_runtime_config` 引号与日志变量笔误。
   - `box4_service.sh`、`ctr.utils`、`ctr.inotify`、`customize.sh`：消除非 POSIX `&>` 与顶层 `return`，补齐 `getNowOutbound` `return`，升级刷入时保留 `sb-edit`/`ctl.sh` 可执行权限。
   - **6.12 4K/16K 提示**：`ebpf-in` 模式下已内置内核级 CNIP 旁路，无需加载 `ipset-lkm`；若切回 TPROXY 模式，**4K 页内核（如 Hanamaki 4K）严禁混刷 16K 版 `ipset-lkm`**。

## English Summary

Hardening changes for `box4` + eBPF/TUN cores while keeping existing workflows intact:

1. **`PROXY_MODE=3` (Core / eBPF / TUN) & Residual Rule Cleanup**:
   - Documents `PROXY_MODE=3` in `box/scripts/tproxy.conf` and splits `100.0.0.0/8` into `100.0.0.0/10` + `100.128.0.0/9` so Tailscale CGNAT (`100.64.0.0/10`) is not bypassed/blackholed.
   - Updates `box/scripts/box.tproxy` to detect and tear down leftover `PROXY_PREROUTING` chains and `runtime_tproxy.conf` when entering or stopping Core mode.
2. **Non-OnePlus Firewall Guard & Log/Loopback Hardening**:
   - Guards `oneplus_a16_fix()` in `box/scripts/box.service` behind `fw_OUTPUT_oplus_dns` existence checks so HyperOS/AOSP `netd` firewall chains are preserved; rotates oversized core logs (>2 MiB); deduplicates `ping_fix` rules with `-C`; skips `tun_forward` when `tun0` is absent.
   - Short-circuits `box/scripts/net.inotify` under `PROXY_MODE=3` and deduplicates `BYPASS_IP` / `BYPASS_IP6` rules.
3. **WebUI Mode & Status Parity**:
   - Adds `CORE (eBPF/TUN)` (`3`) to `box/scripts/box.webui` and `webui/src/features/dashboard/components/DashboardPage.tsx`, reports `service_running` in Core mode, and escapes multiline `check.log` output.
4. **Android 16 / 6.12 Kernel & POSIX Hardening (`v5.2-core-r3`)**:
   - Fixes empty POSIX functions, narrows 3-day `.log` pruning scope, fixes `ping_fix()` IPv6 `icmpv6` + `ip6table_nat`/`PROXY_MODE=3` guards, adds `ulimit -l unlimited`, improves `wait_bin_listen()` for eBPF & early crash exit, and merges `sb-edit` staged restart hook in `box.service`.
   - Adds `/sys/module/` fallback (`ip6table_nat`, `xt_REDIRECT`, etc.) and `EBPF` capability reporting in `box.webui` / `box.tproxy`; fixes `save_runtime_config()` quoting & bypass interface log typo.
   - Replaces non-POSIX `&>` in `box4_service.sh` / `ctr.utils`, fixes `ctr.inotify` top-level `return` & `ctr.utils` `getNowOutbound()` missing `return`, and preserves `sb-edit` / `ctl.sh` execute bits in `customize.sh`.
   - **4K vs 16K kernel note**: `ebpf-in` needs no `ipset-lkm`; if falling back to TPROXY, never load a 16K `ipset-lkm` module on a 4K kernel.
