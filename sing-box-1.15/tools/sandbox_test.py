"""Sandbox-check generated Box4 installers and failure paths; no device use.
Without a ZIP, make deterministic temporary fixture ZIPs then test them. Permission
stubs check control flow only, not Android chmod/ownership/SELinux or power-loss.
"""
import argparse
import hashlib
import os
import pathlib
import shutil
import subprocess
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SH_DEFAULT = shutil.which("sh") or r"C:\Users\Administrator\tools\mingit\usr\bin\sh.exe"
USER_CONFIG = '''# original override syntax, repetitions and order are shell code
bin_name="mihomo"
if true; then
  alpha=one
fi
if true; then
  beta=two
fi
PROXY_MODE="first"
if true; then
  PROXY_MODE="TUN"
fi
box_path="/custom"
bin_path="${box_path}/bin/${bin_name}"
'''
STUBS = r'''#!/bin/sh
ui_print() { :; }
set_perm() { :; }
set_perm_recursive() { :; }
abort() { printf 'abort: %s\n' "$*"; exit 1; }
pidof() { [ "$1" = sing-box ] && [ "$TEST_RUNNING" = 1 ]; }
inotifyd() { :; }
cp() {
  case "$FAIL_AT:$*" in
    core-copy:*sing-box.install.*|json-copy:*config.json.install.*|json-copy:*config.json.new.install.*|backup-copy:*previous.*|backup-copy-json:*config.json.previous.stage.*|backup-copy-new:*config.json.new.previous.stage.*|backup-copy-config:*box.config.previous.stage.*|backup-copy-script:*box.service.previous.stage.*|backup-keep-copy:*previous.stage.*.keep) for last do :; done; printf partial > "$last"; return 1 ;;
    script-copy:*box.service*) return 1 ;;
  esac
  command cp "$@"
}
chmod() { case "$FAIL_AT:$*" in core-chmod:*sing-box.install.*) return 1 ;; esac; :; }
mv() {
  case "$FAIL_AT:$FAIL_USED:$*" in
    backup-rename:0:*previous|backup-rename-late:0:*box.config.previous) FAIL_USED=1; return 1 ;;
  esac
  case "$FAIL_AT:$*" in
    core-rename:*sing-box.install.*|config-rename:*box.config.install.*|json-rename:*config.json.install.*|json-rename:*config.json.new.install.*|script-rename:*/.box4-install.*/*box.service) return 1 ;;
  esac
  command mv "$@"
}
'''


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def shell_path(path):
    if os.name == "nt":
        s = path.resolve().as_posix()
        return "/" + s[0].lower() + s[2:]
    return str(path)


def run(sh, script, cwd, env=None, syntax=False):
    e = os.environ.copy()
    e["PATH"] = str(sh.parent) + os.pathsep + e.get("PATH", "")
    e.update(env or {})
    return subprocess.run([str(sh), "-n" if syntax else "-s"], input=script, cwd=cwd, env=e, capture_output=True, text=True)


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def install_case(z, sh, root, title, flavor="custom", fail="", arch="arm64", running=False, bootmode="true", prior_backups=True):
    with tempfile.TemporaryDirectory(dir=root, prefix="case-") as d:
        t = pathlib.Path(d)
        mod, adb = t / "mod", t / "adb"
        for i in z.infolist():
            dst = mod / i.filename
            need(dst.resolve().is_relative_to(mod.resolve()), "unsafe ZIP path")
            if not i.is_dir():
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(z.read(i))
        adb.mkdir()
        box = adb / "box"
        old_core = b"old-core"
        old_json = z.read("config.json.legacy") if flavor == "legacy" else b'{"old":true}\n'
        old_new = b'{"preexisting-new":true}\n'
        older_core_backup = b"older rollback core\n"
        if flavor != "fresh":
            for sub in ("bin", "scripts", "sing-box"):
                (box / sub).mkdir(parents=True, exist_ok=True)
            (box / "bin/sing-box").write_bytes(old_core)
            (box / "bin/sing-box.previous").write_bytes(older_core_backup)
            (box / "bin/mihomo").write_bytes(b"other-core")
            (box / "sing-box/config.json").write_bytes(old_json)
            (box / "sing-box/config.json.new").write_bytes(old_new)
            (box / "sing-box/config.json.new.previous").write_bytes(b"older template backup\n")
            (box / "scripts/box.config").write_text(USER_CONFIG, encoding="utf-8", newline="\n")
            (box / "scripts/box.service").write_text("old service\n", encoding="utf-8")
            (box / "scripts/aaa-existing").write_bytes(b"old first script\n")
            (mod / "box/scripts/aaa-existing").write_bytes(b"new first script\n")
            (mod / "box/scripts/aab-added").write_bytes(b"newly added script\n")
            if prior_backups:
                for rel in ("sing-box/config.json", "scripts/box.config", "scripts/box.service", "scripts/aaa-existing", "scripts/aab-added"):
                    (box / (rel + ".previous")).write_bytes(("sentinel " + rel + "\n").encode())
            else:
                for backup in box.rglob("*.previous"):
                    backup.unlink()
        before = snapshot(adb)
        before_box = snapshot(box) if box.exists() else {}
        text = z.read("customize.sh").decode().replace("/data/adb", shell_path(adb))
        text = text.replace('unzip -qo "${ZIPFILE}" -x \'META-INF/*\' -d $MODPATH', ":")
        text = text.replace("rm -f customize.sh", ":")
        result = run(sh, STUBS + text, t, {"MODPATH": shell_path(mod), "ARCH": arch, "BOOTMODE": bootmode, "FAIL_AT": fail, "FAIL_USED": "0", "TEST_RUNNING": "1" if running else "0"})
        output = result.stdout + result.stderr
        failing = bool(fail) or arch not in ("arm64", "aarch64") or running or bootmode != "true"
        need((result.returncode != 0) == failing, f"{title}: exit {result.returncode}\n{output}")
        if arch not in ("arm64", "aarch64") or running or bootmode != "true":
            need(snapshot(adb) == before, f"{title}: preflight changed installed tree")
            need(not (adb / "service.d").exists(), f"{title}: service dir created before preflight")
        elif fail:
            need((box / "bin/sing-box").read_bytes() == old_core, f"{title}: core changed")
            need((box / "sing-box/config.json").read_bytes() == old_json, f"{title}: JSON changed")
            need((box / "sing-box/config.json.new").read_bytes() == old_new, f"{title}: pre-existing .new lost")
            need(snapshot(box) == before_box, f"{title}: live tree or prior .previous generation changed\n{output}")
            need((box / "scripts/box.config").read_text(encoding="utf-8") == USER_CONFIG, f"{title}: user box.config changed")
            need((box / "scripts/box.service").read_text(encoding="utf-8") == "old service\n", f"{title}: prior service not restored")
            need(not list(box.rglob("*.install.*")), f"{title}: staging leaked")
            need(not list(box.rglob("*.previous.*")), f"{title}: backup temp leaked")
        else:
            need((box / "bin/sing-box").read_bytes() == z.read("box/bin/sing-box"), f"{title}: bundled core wrong")
            config = box / "sing-box/config.json"
            if flavor == "fresh":
                need(config.read_bytes() == z.read("box/sing-box/config.json"), f"{title}: fresh config wrong")
                need(not (box / "bin/sing-box.previous").exists(), f"{title}: unexpected backup")
            else:
                need((box / "bin/mihomo").read_bytes() == b"other-core", f"{title}: unrelated core changed")
                need((box / "bin/sing-box.previous").read_bytes() == old_core, f"{title}: core backup missing")
                need((box / "sing-box/config.json.previous").read_bytes() == old_json, f"{title}: JSON backup missing")
                need((box / "scripts/box.config.previous").read_text(encoding="utf-8") == USER_CONFIG, f"{title}: config backup missing")
                if flavor == "legacy":
                    need(config.read_bytes() == z.read("box/sing-box/config.json"), f"{title}: legacy config not migrated")
                    need((box / "sing-box/config.json.new").read_bytes() == old_new, f"{title}: legacy update changed existing .new")
                    need((box / "sing-box/config.json.new.previous").read_bytes() == b"older template backup\n", f"{title}: legacy update changed old .new rollback")
                else:
                    need(config.read_bytes() == old_json, f"{title}: custom JSON overwritten")
                    need((box / "sing-box/config.json.new").read_bytes() == z.read("box/sing-box/config.json"), f"{title}: custom JSON did not replace .new with template")
                    need((box / "sing-box/config.json.new.previous").read_bytes() == old_new, f"{title}: overwritten .new not backed up")
                merged = (box / "scripts/box.config").read_text(encoding="utf-8")
                need(merged.endswith(USER_CONFIG), f"{title}: user shell changed")
                probe = run(sh, merged + '\nprintf "RESULT:%s:%s:%s:%s:%s:%s\\n" "$bin_name" "$alpha" "$beta" "$bin_path" "$PROXY_MODE" "$default_outbound"\n', t)
                need(probe.returncode == 0 and "RESULT:mihomo:one:two:/custom/bin/mihomo:TUN:direct" in probe.stdout, f"{title}: shell config semantics changed\n{probe.stderr}")
                # Demonstrate manual restore with same-directory staging.
                for rel in ("bin/sing-box", "sing-box/config.json", "scripts/box.config"):
                    target = box / rel
                    stage = target.with_name(target.name + ".restore")
                    shutil.copyfile(str(target) + ".previous", stage)
                    stage.replace(target)
                need((box / "bin/sing-box").read_bytes() == old_core and config.read_bytes() == old_json, f"{title}: manual rollback")
        print("PASS " + title)


def service_tests(z, sh, root):
    service = z.read("box/scripts/box.service").decode()
    need(run(sh, service, root, syntax=True).returncode == 0, "full box.service sh -n")
    need(run(sh, z.read("customize.sh").decode(), root, syntax=True).returncode == 0, "customize.sh sh -n")
    start = service.index("check_permission() {")
    func = service[start:service.index("\n}\n", start) + 3]
    with tempfile.TemporaryDirectory(dir=root) as d:
        core = pathlib.Path(d) / "sing-box"
        for local, system, denied, wanted in ((True, True, False, 0), (False, True, False, 0), (False, False, False, 1), (True, True, True, 1)):
            core.unlink(missing_ok=True)
            if local:
                core.write_bytes(b"core")
            script = 'log() { :; }; chown() { :; }; id() { echo 0; }; setcap() { :; };\n'
            script += "chmod() { return " + ("1" if denied else "0") + "; }\n"
            script += "which() { " + ("echo /system/bin/sing-box;" if system else "return 1;") + " }\n"
            script += func + f'\nbin_name=sing-box\nbin_path="{shell_path(core)}"\nbox_path="{shell_path(pathlib.Path(d))}"\nbox_user_group=root:net_admin\n'
            script += 'check_permission; rc=$?; printf "RESULT:%s:%s\\n" "$rc" "$bin_path"\n'
            result = run(sh, script, root)
            expected = shell_path(core) if local or not system else "/system/bin/sing-box"
            need(f"RESULT:{wanted}:{expected}" in result.stdout, f"service priority/permission failure: {result.stdout} {result.stderr}")
    print("PASS service priority and chmod failure; syntax checks")


def build_fixtures(sh, root, baseline):
    core = root / "fixture-core"
    raw = b"\x7fELF\x02\x01" + b"\0" * 12 + b"\xb7\x00" + b"not executed fixture"
    core.write_bytes(raw)
    conf = root / "fixture-config.json"
    conf.write_text('{"fixture":true}\n', encoding="utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    builder = pathlib.Path(__file__).with_name("build_box4_sb115.py")
    cmd = [os.sys.executable, "-I", str(builder), "--baseline", str(baseline), "--config", str(conf), "--core", str(core), "--core-sha256", digest, "--label", "fixture-r2", "--shell", str(sh)]
    zips = []
    for name in ("out-a", "out-b"):
        dest = root / name
        p = subprocess.run(cmd + ["--outdir", str(dest)], capture_output=True, text=True)
        need(p.returncode == 0, f"fixture build failed: {p.stderr}")
        zips.append(dest / "box4_v5.2pre-fixture-r2.zip")
    need(zips[0].read_bytes() == zips[1].read_bytes(), "output is nondeterministic")
    snapshot_bytes = zips[0].read_bytes()
    p = subprocess.run(cmd + ["--outdir", str(zips[0].parent)], capture_output=True, text=True)
    need(p.returncode != 0 and zips[0].read_bytes() == snapshot_bytes, "existing package changed")
    core.write_bytes(b"not ELF")
    bad = cmd.copy()
    bad[bad.index("--core-sha256") + 1] = hashlib.sha256(core.read_bytes()).hexdigest()
    p = subprocess.run(bad + ["--outdir", str(root / "bad")], capture_output=True, text=True)
    need(p.returncode != 0 and "ELF64" in p.stderr and not (root / "bad").exists(), "builder ABI guard")
    print("PASS deterministic fixture builds, output preservation, build ABI guard")
    return zips[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", nargs="?", type=pathlib.Path)
    parser.add_argument("core_sha256", nargs="?")
    parser.add_argument("--shell", type=pathlib.Path, default=pathlib.Path(SH_DEFAULT))
    parser.add_argument("--baseline", type=pathlib.Path, default=ROOT / "box4-core-handoff-20261120/packages/box4_v5.2pre.zip")
    parser.add_argument("--tmpdir", type=pathlib.Path, default=pathlib.Path("C:/box4sbx") if os.name == "nt" else pathlib.Path(tempfile.gettempdir()))
    a = parser.parse_args()
    a.tmpdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="box4-r2-tests-", dir=a.tmpdir) as td:
        root = pathlib.Path(td)
        package = a.zip or build_fixtures(a.shell, root, a.baseline)
        with zipfile.ZipFile(package) as z:
            if a.core_sha256:
                need(hashlib.sha256(z.read("box/bin/sing-box")).hexdigest() == a.core_sha256, "core SHA256 mismatch")
            service_tests(z, a.shell, root)
            install_case(z, a.shell, root, "fresh install", flavor="fresh")
            install_case(z, a.shell, root, "legacy migration and manual core/config rollback", flavor="legacy")
            install_case(z, a.shell, root, "custom JSON, existing .new, PROXY_MODE shell semantics")
            install_case(z, a.shell, root, "wrong ABI preflight", arch="x86_64")
            install_case(z, a.shell, root, "running sing-box preflight", running=True)
            for flavor in ("legacy", "custom"):
                faults = ["core-copy", "core-chmod", "json-copy", "backup-copy", "backup-copy-json", "backup-copy-config", "backup-copy-script", "backup-keep-copy", "backup-rename", "backup-rename-late", "script-copy", "script-rename", "json-rename", "config-rename", "core-rename"]
                if flavor == "custom":
                    faults.append("backup-copy-new")
                for f in faults:
                    install_case(z, a.shell, root, flavor + " " + f + " failure preserves live and prior .previous", flavor=flavor, fail=f)
                install_case(z, a.shell, root, flavor + " core-rename failure with absent prior backups", flavor=flavor, fail="core-rename", prior_backups=False)
            install_case(z, a.shell, root, "BOOTMODE false preflight", bootmode="false")
    print("ALL SANDBOX TESTS PASSED")
    print("Host stubs do not validate Android executable mode, ownership, SELinux, watchdog races or power-loss recovery.")


if __name__ == "__main__":
    main()
