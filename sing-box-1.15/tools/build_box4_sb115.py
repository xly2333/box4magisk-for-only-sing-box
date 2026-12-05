"""Build an r2 Box4 ZIP around a hash-pinned sing-box arm64 core.

Pass --baseline, --config, --core, --core-sha256, --label and --outdir to
make inputs/output explicit. Existing ZIPs are never overwritten.
"""
import argparse
import hashlib
import pathlib
import re
import shutil
import subprocess
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ZIP = ROOT / "box4-core-handoff-20261120/packages/box4_v5.2pre.zip"
MIGRATED = ROOT / "core-adapt-work/config-migrated.json"
DEFAULT_CORE = pathlib.Path(r"C:\Users\Administrator\Downloads\64Gram Desktop\sing-box_v1.15.0-alpha.13-xireiki.1_android_arm64")
DEFAULT_SHA = "b3a2f0c6921234a3671f833441450f4b0b121e0e39cf227f02fe50e3cba8d600"
DEFAULT_LABEL = "sb1.15a13-r2"
DEFAULT_OUT = "box4-sb115"
DEFAULT_SH = shutil.which("sh") or r"C:\Users\Administrator\tools\mingit\usr\bin\sh.exe"
SERVICE_OLD = """check_permission() {
    if which ${bin_name} | grep -q "/system/bin/"; then
"""
SERVICE_NEW = """check_permission() {
    # Prefer the bundled core over a same-named system binary.
    if [ -f "${bin_path}" ]; then
        box_user_group="root:net_admin"
        chown "${box_user_group}" "${bin_path}" || return 1
        chmod 0700 "${bin_path}" || return 1
        chown -R "${box_user_group}" "${box_path}" || return 1
        return 0
    elif which ${bin_name} | grep -q "/system/bin/"; then
"""
SERVICE_OLD2 = """    elif [ -f ${bin_path} ]; then
        box_user_group="root:net_admin"
        chown ${box_user_group} ${bin_path}
        chmod 0700 ${bin_path}
        chown -R ${box_user_group} ${box_path}
        return 0
    else
"""


def patch(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"{label}: expected one match, got {text.count(old)}")
    return text.replace(old, new)


def render_service(text):
    text = patch(text, SERVICE_OLD, SERVICE_NEW, "service local-core branch")
    text = patch(text, SERVICE_OLD2, "    else\n", "service duplicate local-core branch")
    # Add a no-op command to upstream comment-only functions, retaining comments.
    pattern = r"(^[A-Za-z_][A-Za-z_0-9]*\(\) \{\n)((?:[ \t]*(?:#[^\n]*)?\n)+)(\})"
    return re.sub(pattern, lambda m: m[1] + m[2] + "    :\n" + m[3], text, flags=re.MULTILINE)


def render_customize(text):
    broken_bootmode = '[ "$BOOTMODE" ! = true ]'
    fixed_bootmode = '[ "$BOOTMODE" != true ]'
    if broken_bootmode in text:
        text = patch(text, broken_bootmode, fixed_bootmode, "BOOTMODE test")
    elif text.count(fixed_bootmode) != 1:
        raise SystemExit("BOOTMODE test: expected one original or corrected test")
    helper = pathlib.Path(__file__).with_name("installer_upgrade.sh").read_text(encoding="utf-8")
    text = patch(text, 'if [ ! -d "$service_dir" ] ; then', helper + '\nif [ ! -d "$service_dir" ] ; then', "installer helper insertion")
    start = text.index("if [ -d /data/adb/box ] ; then\n")
    end_marker = "  mv $MODPATH/box /data/adb/\nfi"
    end = text.index(end_marker, start) + len(end_marker)
    replacement = '''if [ -d /data/adb/box ]; then
  box4_upgrade
  rm -rf "$MODPATH/box"
else
  mv "$MODPATH/box" /data/adb/ || abort "Fresh install move failed"
fi'''
    return text[:start] + replacement + text[end:]


def syntax_check(shell, name, text):
    proc = subprocess.run([str(shell), "-n"], input=text.encode(), capture_output=True)
    if proc.returncode:
        raise SystemExit(f"{name}: sh -n failed: {proc.stderr.decode(errors='replace')}")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core", type=pathlib.Path, default=DEFAULT_CORE)
    p.add_argument("--core-sha256", default=DEFAULT_SHA)
    p.add_argument("--baseline", type=pathlib.Path, default=SRC_ZIP)
    p.add_argument("--config", type=pathlib.Path, default=MIGRATED)
    p.add_argument("--shell", type=pathlib.Path, default=DEFAULT_SH)
    p.add_argument("--label", default=DEFAULT_LABEL)
    p.add_argument("--core-version", default="1.15.0-alpha.13")
    p.add_argument("--version-code", type=int)
    p.add_argument("--outdir", type=pathlib.Path, default=pathlib.Path(DEFAULT_OUT))
    return p.parse_args()


def main():
    a = parse_args()
    if not re.fullmatch(r"[A-Za-z0-9._-]+", a.label):
        raise SystemExit("label may contain only letters, digits, dot, underscore, hyphen")
    core = a.core.read_bytes()
    digest = hashlib.sha256(core).hexdigest()
    if digest != a.core_sha256.lower():
        raise SystemExit(f"core SHA256 mismatch: {digest}")
    if len(core) < 20 or core[:6] != b"\x7fELF\x02\x01" or core[18:20] != b"\xb7\x00":
        raise SystemExit("core must be a little-endian ELF64 AArch64 binary")
    config = a.config.read_bytes()
    outdir = a.outdir if a.outdir.is_absolute() else ROOT / a.outdir
    outzip = outdir / f"box4_v5.2pre-{a.label}.zip"
    if outzip.exists():
        raise SystemExit(f"output exists; choose a new label or directory: {outzip}")
    with zipfile.ZipFile(a.baseline) as src:
        infos = src.infolist()
        original = {i.filename: (i, src.read(i)) for i in infos}
        if len(original) != len(infos):
            raise SystemExit("baseline has duplicate member names")
        if "box/bin/sing-box" in original or "config.json.legacy" in original:
            raise SystemExit("baseline already contains a bundled core/legacy config")
        config_key = "box/sing-box/config.json"
        legacy = original[config_key][1]
        service_key = "box/scripts/box.service"
        service = render_service(original[service_key][1].decode("utf-8"))
        customize = render_customize(original["customize.sh"][1].decode("utf-8"))
        syntax_check(a.shell, service_key, service)
        syntax_check(a.shell, "customize.sh", customize)
        prop = patch(original["module.prop"][1].decode(), "version=v5.2pre", f"version=v5.2pre-{a.label}", "module version")
        current = re.search(r"^versionCode=(\d+)$", prop, re.MULTILINE)
        alpha = re.search(r"alpha\.(\d+)", a.core_version)
        version_code = a.version_code if a.version_code is not None else 2026120500 + (int(alpha[1]) if alpha else 0)
        if not current or not int(current[1]) < version_code <= 2147483647:
            raise SystemExit("version-code must exceed baseline and fit signed 32-bit integer")
        prop = prop[:current.start(1)] + str(version_code) + prop[current.end(1):]
        prop = patch(prop, "description=Use sing-box, clash, v2ray, xray tunnel proxy on Android devices.",
                     "description=Use sing-box, clash, v2ray, xray tunnel proxy on Android devices."
                     f" Bundled sing-box {a.core_version} arm64 core.", "module description")
        replacements = {config_key: config, service_key: service.encode(), "customize.sh": customize.encode(), "module.prop": prop.encode()}
        outdir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=outdir, suffix=".zip.tmp", delete=False) as f:
            stage = pathlib.Path(f.name)
        try:
            with zipfile.ZipFile(stage, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
                for i in infos:
                    zi = zipfile.ZipInfo(i.filename, date_time=i.date_time)
                    zi.external_attr = i.external_attr
                    zi.compress_type = zipfile.ZIP_DEFLATED
                    out.writestr(zi, replacements.get(i.filename, original[i.filename][1]))
                for name, data, mode in (("config.json.legacy", legacy, 0o100644), ("box/bin/sing-box", core, 0o100755)):
                    zi = zipfile.ZipInfo(name, date_time=(2026, 12, 5, 0, 0, 0))
                    zi.external_attr = mode << 16
                    zi.compress_type = zipfile.ZIP_DEFLATED
                    out.writestr(zi, data)
            with outzip.open("xb") as dst, stage.open("rb") as src_file:
                shutil.copyfileobj(src_file, dst)
        finally:
            stage.unlink(missing_ok=True)
    print(f"wrote {outzip} ({outzip.stat().st_size:,} bytes)")
    print(f"core sha256 {digest}")


if __name__ == "__main__":
    main()
