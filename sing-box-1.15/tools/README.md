# Box4 sing-box r2 toolchain

The `sb1.15a15-r2` release embeds the Android ARM64 build that matches the desktop sing-box 1.15.0-alpha.15-xireiki.1 binary. `sb1.15a16-r2` is a separately labelled newer build. Their ZIPs are GitHub release assets; the original release assets/tags remain unchanged.

## r2 installer changes

- Build input paths and SHA-256 are explicit; builder checks ELF64 little-endian AArch64, rejects an existing output, writes deterministically, and validates generated scripts with `sh -n`.
- Installer preflight checks arm64 and refuses a running sing-box process before extracting/updating. Stop ATP first, then the service, and keep Box4/ATP stopped during installation.
- New core/config/service payloads are staged before install. Previous core, config, user `box.config`, replaced `.new` template (when applicable), and scripts are kept in `.previous` backups; same-directory renames are per-file, not a global power-loss transaction.
- Default JSON is migrated only if byte-identical to the previous template. Custom JSON remains untouched and gets the new template in `config.json.new`.
- User `box.config` shell text is appended after defaults without line de-duplication, retaining control flow and later overrides.
- `verify_tun_example.py` extracts the commented TUN inbound and checks it against a passed sing-box executable with isolated temporary config.

## Re-run checks

From the workspace root, for the desktop-matching alpha15 package:

```cmd
"C:\Users\Administrator\tools\Python312\python.exe" -I "core-adapt-tools\sandbox_test.py" "box4-sb115a15-r2\box4_v5.2pre-sb1.15a15-r2.zip" 95a5bcfa3d4d1e526e1f8bae4fa0f33ccac10d0d6882742ab130359e34a90599
"C:\Users\Administrator\tools\Python312\python.exe" -I "box4-core-handoff-20261120\tests\box4_zip_qa.py" --approve "box/sing-box/config.json=8eee6fde19f9cc15a1ca75590bf84188031a67f74cca768e424e0e3d02673a96" "box4-sb115a15-r2\box4_v5.2pre-sb1.15a15-r2.zip"
"C:\Users\Administrator\tools\Python312\python.exe" -I "core-adapt-tools\verify_tun_example.py" --config "core-adapt-work\config-migrated.json" --sing-box "%USERPROFILE%\Desktop\sing-box_v1.14.1-xireiki.1_windows_amd64\sing-box.exe"
```

The Android ZIPs and checksums are retained outside the Git source directory and attached to their r2 GitHub releases.

## Inputs and reproducibility

The branch stores scripts and review notes, not the pinned upstream Box4 baseline ZIP or Android core binaries. To rebuild, obtain the baseline Box4 ZIP from the retained upstream source/hand-off, verify SHA-256 `22b3553f602b4f6f53fb0ecc4c8a11b062ac2885d9a481ca429c509b4f1dd32a`, then pass its path with `--baseline`. Download the exact Android assets listed in the release notes and verify their SHA-256 before passing `--core` and `--core-sha256`; pass the migrated config with `--config`. `installer_upgrade.sh` is embedded by the builder. These tools are currently tested with Python 3.12 and MinGit `sh.exe`; the documented machine paths are local examples, not portable defaults. Release SHA-256 values verify published ZIPs; a byte-for-byte rebuild outside the original workspace has not been demonstrated.
