"""Build a Box4 module variant that bundles a given sing-box arm64 core.

Inputs (read-only):
  * box4-core-handoff-20261120/packages/box4_v5.2pre.zip  (patched Box4 module)
  * core-adapt-work/config-migrated.json                  (1.15 DNS migration)
  * --core PATH / --core-sha256 / --label / --outdir

Defaults reproduce the 1.15.0-alpha.13 build.
"""
import argparse
import hashlib
import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ZIP = ROOT / "box4-core-handoff-20261120/packages/box4_v5.2pre.zip"
MIGRATED = ROOT / "core-adapt-work/config-migrated.json"
DEFAULT_CORE = pathlib.Path(
    r"C:\Users\Administrator\Downloads\64Gram Desktop"
    r"\sing-box_v1.15.0-alpha.13-xireiki.1_android_arm64"
)
DEFAULT_SHA = "b3a2f0c6921234a3671f833441450f4b0b121e0e39cf227f02fe50e3cba8d600"
DEFAULT_LABEL = "sb1.15a13"
DEFAULT_OUT = "box4-sb115"

CUSTOMIZE_OLD = """  awk '!x[$0]++' $MODPATH/box/scripts/box.config > /data/adb/box/scripts/box.config

  rm -rf $MODPATH/box
"""
CUSTOMIZE_NEW = """  awk '!x[$0]++' $MODPATH/box/scripts/box.config > /data/adb/box/scripts/box.config

  # The upstream upgrade path only refreshes box/scripts. Install the bundled
  # core and migrate an untouched default config, while leaving user data and
  # every other core in /data/adb/box/bin alone.
  if [ -f $MODPATH/box/bin/sing-box ] ; then
    mkdir -p /data/adb/box/bin
    cp -f $MODPATH/box/bin/sing-box /data/adb/box/bin/sing-box
    chmod 0755 /data/adb/box/bin/sing-box
    ui_print "- Bundled sing-box core installed to /data/adb/box/bin/sing-box"
  fi

  if [ -f /data/adb/box/sing-box/config.json ] ; then
    if command -v cmp >/dev/null 2>&1 && cmp -s /data/adb/box/sing-box/config.json $MODPATH/config.json.legacy ; then
      cp -f $MODPATH/box/sing-box/config.json /data/adb/box/sing-box/config.json
      ui_print "- Default sing-box config migrated for sing-box 1.15"
    else
      cp -f $MODPATH/box/sing-box/config.json /data/adb/box/sing-box/config.json.new
      ui_print "- Existing sing-box config kept; new template: /data/adb/box/sing-box/config.json.new"
    fi
  else
    mkdir -p /data/adb/box/sing-box
    cp -f $MODPATH/box/sing-box/config.json /data/adb/box/sing-box/config.json
  fi

  rm -rf $MODPATH/box
"""

SERVICE_OLD = """check_permission() {
    if which ${bin_name} | grep -q "/system/bin/"; then
"""
SERVICE_NEW = """check_permission() {
    # Prefer the core shipped in ${box_path}/bin so a bundled core is not
    # silently replaced by a same-named binary in /system/bin.
    if [ -f ${bin_path} ]; then
        box_user_group="root:net_admin"
        chown ${box_user_group} ${bin_path}
        chmod 0700 ${bin_path}
        chown -R ${box_user_group} ${box_path}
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
SERVICE_NEW2 = """    else
"""


def patch(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected 1 match, found {count}")
    return text.replace(old, new)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=pathlib.Path, default=DEFAULT_CORE)
    parser.add_argument("--core-sha256", default=DEFAULT_SHA)
    parser.add_argument("--label", default=DEFAULT_LABEL,
                        help="suffix used in module version and ZIP name")
    parser.add_argument("--core-version", default="1.15.0-alpha.13",
                        help="version text shown in module.prop description")
    parser.add_argument("--outdir", default=DEFAULT_OUT)
    return parser.parse_args()


def main():
    args = parse_args()
    core_bytes = args.core.read_bytes()
    digest = hashlib.sha256(core_bytes).hexdigest()
    if digest != args.core_sha256:
        raise SystemExit(f"core hash mismatch: {digest}")
    migrated = MIGRATED.read_bytes()

    out_dir = ROOT / args.outdir
    out_zip = out_dir / f"box4_v5.2pre-{args.label}.zip"
    out_dir.mkdir(parents=True, exist_ok=True)
    if out_zip.exists():
        out_zip.unlink()

    with zipfile.ZipFile(SRC_ZIP) as src:
        original = {info.filename: (info, src.read(info)) for info in src.infolist()}
        config_key = "box/sing-box/config.json"
        legacy = original[config_key][1]

        service_key = "box/scripts/box.service"
        service_text = original[service_key][1].decode("utf-8")
        service_text = patch(service_text, SERVICE_OLD, SERVICE_NEW, "box.service first branch")
        service_text = patch(service_text, SERVICE_OLD2, SERVICE_NEW2, "box.service duplicate branch")

        customize_text = original["customize.sh"][1].decode("utf-8")
        customize_text = patch(customize_text, CUSTOMIZE_OLD, CUSTOMIZE_NEW, "customize.sh upgrade path")

        prop_text = original["module.prop"][1].decode("utf-8")
        prop_text = patch(prop_text, "version=v5.2pre", f"version=v5.2pre-{args.label}", "module.prop version")
        prop_text = patch(
            prop_text,
            "description=Use sing-box, clash, v2ray, xray tunnel proxy on Android devices.",
            "description=Use sing-box, clash, v2ray, xray tunnel proxy on Android devices."
            f" Bundled sing-box {args.core_version} arm64 core.",
            "module.prop description",
        )

        replacements = {
            config_key: migrated,
            service_key: service_text.encode("utf-8"),
            "customize.sh": customize_text.encode("utf-8"),
            "module.prop": prop_text.encode("utf-8"),
        }

        with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
            for info in src.infolist():
                data = replacements.get(info.filename, original[info.filename][1])
                if info.filename == config_key:
                    # Preserve the original permissions of the template.
                    pass
                new_info = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                new_info.external_attr = info.external_attr
                new_info.compress_type = zipfile.ZIP_DEFLATED
                out.writestr(new_info, data)

            for name, data, mode in (
                ("config.json.legacy", legacy, 0o100644),
                ("box/bin/sing-box", core_bytes, 0o100755),
            ):
                new_info = zipfile.ZipInfo(name, date_time=(2026, 12, 4, 0, 0, 0))
                new_info.external_attr = mode << 16
                new_info.compress_type = zipfile.ZIP_DEFLATED
                out.writestr(new_info, data)

    size = out_zip.stat().st_size
    print(f"wrote {out_zip} ({size:,} bytes)")
    print(f"core sha256 {digest}")


if __name__ == "__main__":
    main()
