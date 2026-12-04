"""Sandbox tests for the patched Box4 installer and core-priority logic.

Runs the shipped customize.sh and the shipped check_permission() under MinGit sh
against a temporary fake /data/adb tree. Nothing outside the sandbox is touched.
"""
import hashlib
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
ZIP = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "box4-sb115/box4_v5.2pre-sb1.15a13.zip"
SH = pathlib.Path(r"C:\Users\Administrator\tools\mingit\usr\bin\sh.exe")

MIGRATED_SHA = hashlib.sha256(
    zipfile.ZipFile(ZIP).read("box/sing-box/config.json")).hexdigest()
LEGACY_SHA = "54cb34a2911f8740c62db5d828ca3a98b3e8010219d5812ff1c854d2a388fef1"
CORE_SHA = sys.argv[2] if len(sys.argv) > 2 else "b3a2f0c6921234a3671f833441450f4b0b121e0e39cf227f02fe50e3cba8d600"

STUBS = """#!/bin/sh
ui_print() { echo "ui_print: $*"; }
set_perm() { :; }
set_perm_recursive() { :; }
abort() { echo "abort: $*"; exit 1; }
pidof() { return 1; }
inotifyd() { :; }
chmod() { :; }
"""


def legacy_text():
    with zipfile.ZipFile(ZIP) as z:
        return z.read("config.json.legacy").decode("utf-8")


def sha(path):
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(script, cwd, env_extra=None):
    env = {"PATH": r"C:\Users\Administrator\tools\mingit\usr\bin;C:\Windows\System32",
           "TMPDIR": str(cwd)}
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run([str(SH), str(script)], cwd=str(cwd), env=env,
                          capture_output=True, text=True)
    return proc


def prepare_customize(work, sandbox_shell):
    """Rewrite absolute device paths to sandbox paths and skip the unzip step."""
    text = (work / "customize.sh").read_text(encoding="utf-8")
    text = text.replace('/data/adb', sandbox_shell + "/data/adb")
    text = text.replace('unzip -qo "${ZIPFILE}" -x \'META-INF/*\' -d $MODPATH', ':')
    text = text.replace('rm -f customize.sh', ':')
    path = work / "customize.sandbox.sh"
    path.write_text(STUBS + text, encoding="utf-8", newline="\n")
    return path


def extract_module(work, modpath):
    with zipfile.ZipFile(ZIP) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            target = modpath / info.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(info))
    return modpath


def assert_true(cond, message):
    if not cond:
        raise AssertionError(message)


def scenario(name, user_config=None, seed_other_core=False):
    import uuid
    base = pathlib.Path("C:/box4sbx")
    base.mkdir(exist_ok=True)
    tmp = base / uuid.uuid4().hex
    try:
        return _scenario(name, tmp, user_config, seed_other_core)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _scenario(name, tmp, user_config, seed_other_core):
        work = tmp / "work"
        work.mkdir(parents=True)
        sandbox = tmp / "sandbox"
        modpath = work / "modpath"
        modpath.mkdir()
        extract_module(work, modpath)
        shutil.copy2(modpath / "customize.sh", work / "customize.sh")
        shell_root = "/c/box4sbx/" + tmp.name

        adb = sandbox / "data/adb"
        adb.mkdir(parents=True, exist_ok=True)  # exists on a real device
        box = adb / "box"
        if user_config is not None or seed_other_core:
            (box / "sing-box").mkdir(parents=True)
            (box / "bin").mkdir(parents=True)
            (box / "scripts").mkdir(parents=True)
            (box / "scripts/box.config").write_text(
                (modpath / "box/scripts/box.config").read_text(encoding="utf-8")
                + "\n# user line kept\ncustom_user_value=1\n", encoding="utf-8", newline="")
            if user_config is not None:
                (box / "sing-box/config.json").write_text(user_config, encoding="utf-8", newline="")
            if seed_other_core:
                (box / "bin/mihomo").write_bytes(b"other-core")

        script = prepare_customize(work, shell_root + "/sandbox")
        proc = run(script, work, {"MODPATH": shell_root + "/work/modpath"})
        out = proc.stdout + proc.stderr
        assert_true(proc.returncode == 0, f"{name}: installer exit {proc.returncode}\n{out}")

        target_box = adb / "box"
        if not (target_box / "bin/sing-box").exists():
            tree = sorted(str(p.relative_to(sandbox)) for p in sandbox.rglob("*"))
            raise AssertionError(f"{name}: bundled core missing\ninstaller output:\n{out}\ntree:\n" + "\n".join(tree[:40]))
        assert_true(sha(target_box / "bin/sing-box") == CORE_SHA, f"{name}: bundled core corrupted")
        config = target_box / "sing-box/config.json"
        assert_true(config.exists(), f"{name}: config missing")
        new_template = target_box / "sing-box/config.json.new"

        if user_config is None:
            assert_true(sha(config) == MIGRATED_SHA, f"{name}: expected migrated config")
            assert_true(not new_template.exists(), f"{name}: unexpected .new file")
        elif user_config.strip() == legacy_text().strip():
            assert_true(sha(config) == MIGRATED_SHA, f"{name}: untouched default not migrated")
            assert_true(not new_template.exists(), f"{name}: unexpected .new file")
        else:
            assert_true(config.read_text(encoding="utf-8") == user_config,
                        f"{name}: user config was overwritten")
            assert_true(new_template.exists() and sha(new_template) == MIGRATED_SHA,
                        f"{name}: new template not provided")

        if seed_other_core:
            assert_true((target_box / "bin/mihomo").read_bytes() == b"other-core",
                        f"{name}: unrelated core was modified")

        merged = (target_box / "scripts/box.config").read_text(encoding="utf-8")
        if user_config is not None or seed_other_core:
            assert_true("custom_user_value=1" in merged, f"{name}: user box.config lost")
        assert_true('bin_name="sing-box"' in merged, f"{name}: merged config incomplete")
        print(f"PASS {name}")
        return out


def service_priority_test():
    """Run the shipped check_permission() with stubbed device commands."""
    with zipfile.ZipFile(ZIP) as z:
        text = z.read("box/scripts/box.service").decode("utf-8")
    start = text.index("check_permission() {")
    end = text.index("\n}\n", start) + 3
    func = text[start:end]

    cases = [
        ("local core wins over /system/bin", True, True, "0", "local"),
        ("system core used when no local core", False, True, "0", "system"),
        ("no core at all", False, False, "1", None),
    ]
    with tempfile.TemporaryDirectory(prefix="box4-svc-") as tmp:
        work = pathlib.Path(tmp)
        core = work / "box/bin/sing-box"
        core.parent.mkdir(parents=True)
        for name, has_local, has_system, want_rc, want in cases:
            if has_local:
                core.write_bytes(b"core")
            elif core.exists():
                core.unlink()
            which_stub = ("which() { echo /system/bin/sing-box; }\n" if has_system
                          else "which() { return 1; }\n")
            script = work / "t.sh"
            script.write_text(
                "#!/bin/sh\n"
                "log() { :; }\n"
                "chown() { :; }\n"
                "chmod() { :; }\n"
                + which_stub +
                "id() { echo 0; }\n"
                "awk() { :; }\n"
                "setcap() { :; }\n"
                + func
                + f'\nbin_name=sing-box\nbox_path="{work}/box"\nbin_path="{core}"\n'
                  'box_user_group="root:net_admin"\n'
                  'check_permission; rc=$?\n'
                  'echo "rc=$rc bin_path=$bin_path"\n',
                encoding="utf-8", newline="\n")
            proc = run(script, work)
            out = (proc.stdout + proc.stderr).strip()
            assert_true(proc.returncode == 0, f"{name}: shell error\n{out}")
            assert_true(f"rc={want_rc}" in out, f"{name}: unexpected result\n{out}")
            if want == "local":
                assert_true(str(core) in out.split("bin_path=")[-1], f"{name}: core path overridden\n{out}")
            elif want == "system":
                assert_true("/system/bin/sing-box" in out.split("bin_path=")[-1],
                            f"{name}: system core not selected\n{out}")
            print(f"PASS {name}")


def main():
    service_priority_test()
    legacy = None
    with zipfile.ZipFile(ZIP) as z:
        legacy = z.read("config.json.legacy").decode("utf-8")
    scenario("fresh install")
    scenario("upgrade with untouched default config", user_config=legacy, seed_other_core=True)
    scenario("upgrade with user-modified config", user_config='{"log":{"level":"warn"}}\n', seed_other_core=True)
    print("ALL SANDBOX TESTS PASSED")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
