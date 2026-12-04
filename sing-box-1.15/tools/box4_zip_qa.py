#!/usr/bin/env python3
"""Read-only acceptance checks for an installable Box4 ZIP."""
import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit

MODULE_ID = "box4"
REQUIRED_FILES = {
    "module.prop",
    "META-INF/com/google/android/update-binary",
    "META-INF/com/google/android/updater-script",
    "customize.sh",
    "box4_service.sh",
    "uninstall.sh",
}
WEB_ROOTS = ("webroot", "webroot/index.html", "webroot/index.htm")
T_PROXY = "box/scripts/box.tproxy"
# Hashes below are tied to retained local evidence; see --references output.
T_PROXY_BASE_SHA256 = "e25f658602886d9289a93fd706a448f2d6633cd01bfe4302e087b33f34642720"
T_PROXY_PATCHED_SHA256 = "ecadbdd142341065174e7f0bc36a6490148eb66225db45ebb111a088e450c619"
T_PROXY_PATCH_LINE = b'''        printf '%b%s [%s]: %s\\033[0m\\n' "$color_code" "$timestamp" "$level" "$message" >&2'''
MAX_ENTRIES = 20000
MAX_TOTAL_SIZE = 512 * 1024 * 1024
MAX_FILE_SIZE = 256 * 1024 * 1024
PRIVATE_PARTS = {
    "logs", "log", "cache", "caches", "backup", "backups", "private",
    "profiles", "profile", "subscriptions", "subscription", "secrets", "userdata",
    "user-data", "runtime", "tmp", "temp",
}
PRIVATE_NAMES = {
    "config.json", "config.yaml", "config.yml", "config.jsonc", "tproxy.conf",
    "runtime_tproxy.conf", "run.log", "run.log.bak", "error_sing-box.log",
    "run_error.log", "cache.db", "sing-box.pid", "credentials.json",
}
# Exact official defaults checked against both the retained upstream source
# archive (revision 6ff4307060d4) and box4-build-controlled.
OFFICIAL_DEFAULT_SHA256 = {
    "box/clash/config.yaml": "513819bd435552532bce6892f4d4e079ea21e04363cd1ca18afa36829f5fb037",
    "box/hysteria/config.yaml": "cce262b0516c04c6ed8f2c19849431bb6bc86150bb54784b9b4055b881096fca",
    "box/mihomo/config.yaml": "833d74cd3cf2c7c5edd06af9b5eecf7b1db7e4ab0b647a96693158bf7207fb34",
    "box/sing-box/config.json": "54cb34a2911f8740c62db5d828ca3a98b3e8010219d5812ff1c854d2a388fef1",
    "box/xray/config.json": "73aa190a45b434fa6f971feb1c171d7c7005d6bc358e9c4514b3b4d0aa773c45",
    "box/scripts/tproxy.conf": "3b4db02db2607d4a0fe85ddf2672c7b3ff48c16a82924fa4c486bb7d53f8a921",
    "box/run/cn.zone": "06a4e680b727fffb0513767854c325a1321080eeec59a06191b4949a08e480dc",
    "box/run/cn_ipv6.zone": "9de9270d2be7f7c48f2175b5b8151f2e32c51c933a24677b141c126eb0d76f37",
}

# Exact path/hash pairs approved for a single run via --approve.
EXTRA_APPROVED = {}

URL_ATTR_RE = re.compile(r'''(?:src|href|poster|data-src)\s*=\s*(["'])(.*?)\1''', re.I | re.S)
CSS_URL_RE = re.compile(r'''url\(\s*(["']?)(.*?)\1\s*\)''', re.I | re.S)


class QaError(Exception):
    pass


def fail(message):
    raise QaError(message)


def check_member_name(raw):
    if not raw or "\\" in raw or "\x00" in raw:
        fail(f"unsafe ZIP path: {raw!r}")
    if raw.startswith(("/", "//")) or re.match(r"^[A-Za-z]:", raw):
        fail(f"absolute ZIP path: {raw!r}")
    name = raw[:-1] if raw.endswith("/") else raw
    parts = name.split("/")
    if any(part in ("", ".", "..") for part in parts):
        fail(f"non-canonical or traversing ZIP path: {raw!r}")
    if any(".." in part or ":" in part or part.endswith((" ", ".")) for part in parts):
        fail(f"ambiguous or platform-sensitive ZIP path: {raw!r}")
    return "/".join(parts)


def is_private(name, payload=None, is_dir=False):
    parts = [part.casefold() for part in name.split("/")]
    leaf = parts[-1]
    digest = hashlib.sha256(payload).hexdigest() if payload is not None else None
    approved = {value for value in (OFFICIAL_DEFAULT_SHA256.get(name), EXTRA_APPROVED.get(name)) if value}
    if digest is not None and digest in approved:
        return False
    if name == "box/run" and is_dir:
        return False
    if name.startswith("box/run/"):
        return True
    if any(part in PRIVATE_PARTS or part == "run" for part in parts):
        return True
    if leaf in PRIVATE_NAMES:
        return True
    if leaf.endswith((".bak", ".backup", ".log", ".pid", ".db-wal", ".db-shm")):
        return True
    if leaf.startswith(("run.log.", "error_", "config.json.bak")):
        return True
    return False


def parse_prop(payload):
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError:
        fail("module.prop is not UTF-8")
    values = {}
    for line_no, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in line:
            fail(f"module.prop line {line_no} is not key=value")
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if not key or key in values:
            fail(f"module.prop has empty or duplicate key at line {line_no}")
        values[key] = value
    for field in ("id", "name", "version", "versionCode", "author", "description"):
        if not values.get(field):
            fail(f"module.prop missing required metadata: {field}")
    if values["id"] != MODULE_ID:
        fail(f"module.prop id is {values['id']!r}; expected {MODULE_ID!r}")
    if not values["versionCode"].isdigit():
        fail("module.prop versionCode must be an integer")
    return values


def verify_installer(names, files):
    missing = sorted(REQUIRED_FILES - names)
    if missing:
        fail("missing install structure: " + ", ".join(missing))
    update = files["META-INF/com/google/android/update-binary"]
    if not update or len(update) > 2 * 1024 * 1024:
        fail("update-binary is empty or unexpectedly large")
    if b"#!/" not in update[:4096] and not update.startswith(b"\\x7fELF"):
        fail("update-binary has no recognizable script or ELF launcher header")
    if update.startswith(b"#!/"):
        first_line = update.splitlines()[0]
        if b"sh" not in first_line and b"python" not in first_line:
            fail("update-binary script has an unsupported interpreter")
    for path in ("customize.sh", "box4_service.sh", "uninstall.sh"): 
        if not files[path].strip():
            fail(f"installer entry is empty: {path}")
    script = files["customize.sh"]
    if b"module.prop" not in script and b"META-INF" not in script:
        fail("customize.sh does not appear to handle module installation")


def local_url_path(ref):
    ref = unquote(ref.strip())
    if not ref or ref.startswith("#"):
        return None
    parsed = urlsplit(ref)
    if parsed.scheme or parsed.netloc or ref.startswith(("//", "data:", "blob:")):
        return None
    path = parsed.path
    if not path:
        return None
    if "\\" in path or "\x00" in path:
        fail(f"unsafe web resource reference: {ref!r}")
    return path


def normalize_web_ref(ref, base):
    path = local_url_path(ref)
    if path is None:
        return None
    if path.startswith("/"):
        path = path.lstrip("/")
        base = "webroot/index.html"
    stack = list(PurePosixPath(base).parts[:-1])
    for part in path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not stack:
                fail(f"web resource escapes archive root: {ref!r}")
            stack.pop()
        else:
            stack.append(part)
    return "/".join(stack)


def verify_webroot(names, files):
    roots = [name for name in WEB_ROOTS if name in names]
    if "webroot" not in names and not any(name.startswith("webroot/") for name in names):
        fail("webroot directory is missing")
    htmls = sorted(name for name in names if name.startswith("webroot/") and name.lower().endswith((".html", ".htm")))
    if not htmls:
        fail("webroot has no HTML entry point")
    entries = [name for name in htmls if name.lower() in ("webroot/index.html", "webroot/index.htm")]
    if not entries:
        fail("webroot/index.html or webroot/index.htm is missing")
    scanned = 0
    for name in sorted(n for n in names if n.startswith("webroot/") and n.lower().endswith((".html", ".htm", ".css", ".js", ".mjs", ".json", ".webmanifest"))):
        data = files.get(name)
        if data is None or len(data) > 8 * 1024 * 1024:
            continue
        scanned += 1
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            fail(f"web resource is not UTF-8: {name}")
        refs = []
        if name.lower().endswith((".html", ".htm")):
            refs.extend(match.group(2) for match in URL_ATTR_RE.finditer(text))
            refs.extend(re.findall(r'''(?:src|href)\s*:\s*["']([^"']+)["']''', text, re.I))
        if name.lower().endswith(".css"):
            refs.extend(match.group(2) for match in CSS_URL_RE.finditer(text))
        if name.lower().endswith((".js", ".mjs")):
            refs.extend(re.findall(r'''(?:import\s*(?:\([^)]*\)|[^"']*?from\s*)|export\s+[^"']*?from\s*)["']([^"']+)["']''', text))
        if name.lower().endswith((".json", ".webmanifest")):
            try:
                import json
                obj = json.loads(text)
                for item in obj.get("icons", []) if isinstance(obj, dict) else []:
                    if isinstance(item, dict) and isinstance(item.get("src"), str):
                        refs.append(item["src"])
            except ValueError:
                fail(f"invalid JSON web resource: {name}")
        for ref in refs:
            target = normalize_web_ref(ref, name)
            if target is None:
                continue
            if target not in names:
                # Extensionless SPA paths are routes, not static asset references.
                if not PurePosixPath(target).suffix:
                    continue
                fail(f"broken web asset reference in {name}: {ref!r} -> {target!r}")
    if scanned == 0:
        fail("webroot contains no scannable UTF-8 entry resources")
    return entries[0]


def verify_tproxy(files):
    payload = files.get(T_PROXY)
    if payload is None:
        fail(f"required bundled script missing: {T_PROXY}")
    digest = hashlib.sha256(payload).hexdigest()
    if digest == T_PROXY_PATCHED_SHA256:
        return "exact reviewed local delivery fingerprint"
    if T_PROXY_BASE_SHA256 and digest == T_PROXY_BASE_SHA256:
        fail("box.tproxy matches the unmodified runtime snapshot; reviewed one-line fix is absent")
    lines = payload.splitlines()
    matches = [line for line in lines if b"printf" in line and b"${message}" in line]
    if len(matches) != 1 or matches[0] != T_PROXY_PATCH_LINE:
        fail("box.tproxy does not match the reviewed single-line printf modification")
    fail(f"box.tproxy contains the expected printf line but has unreviewed content (sha256 {digest})")


def inspect_zip(path):
    errors = []
    try:
        with zipfile.ZipFile(path, "r") as archive:
            infos = archive.infolist()
            if not infos:
                fail("ZIP archive is empty")
            if len(infos) > MAX_ENTRIES:
                fail(f"archive has too many entries ({len(infos)} > {MAX_ENTRIES})")
            names = set()
            canonical_by_case = {}
            total_size = 0
            files = {}
            directories = set()
            for info in infos:
                name = check_member_name(info.filename)
                if info.is_dir():
                    directories.add(name)
                folded = name.casefold()
                if folded in canonical_by_case:
                    fail(f"duplicate or case-colliding ZIP path: {name!r}")
                canonical_by_case[folded] = name
                names.add(name)
                mode = info.external_attr >> 16
                if mode & 0o170000 == 0o120000:
                    fail(f"symbolic link entry is not accepted: {name!r}")
                if info.flag_bits & 1:
                    fail(f"encrypted ZIP entry is not accepted: {name!r}")
                total_size += info.file_size
                if info.file_size > MAX_FILE_SIZE or total_size > MAX_TOTAL_SIZE:
                    fail("archive exceeds configured uncompressed size limits")
                if not info.is_dir():
                    data = archive.read(info)
                    files[name] = data
            bad_crc = archive.testzip()
            if bad_crc is not None:
                fail(f"CRC/decompression failure in {bad_crc!r}")
    except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
        fail(f"cannot read ZIP safely: {exc}")

    private = sorted(name for name in names if is_private(name, files.get(name), name in directories))
    if private:
        fail("private, runtime, or modified unapproved content detected: " + ", ".join(private[:12]))
    if "module.prop" not in files:
        fail("module.prop must be at the ZIP root")
    metadata = parse_prop(files["module.prop"])
    verify_installer(names, files)
    entry = verify_webroot(names, files)
    tproxy_result = verify_tproxy(files)
    print(f"PASS: {path}")
    print(f"  entries: {len(infos)}; uncompressed bytes: {total_size}")
    print(f"  module: {metadata['id']} / {metadata['name']} / {metadata['version']}")
    print("  installer: META-INF update-binary + updater-script; module hooks present")
    print(f"  webroot: {entry}; local asset references resolved")
    print(f"  {T_PROXY}: {tproxy_result}")
    print("  ZIP paths, CRC, size limits, and private-content checks passed")


def main():
    parser = argparse.ArgumentParser(description="Read-only Box4 installable ZIP acceptance checker")
    parser.add_argument("zip_path", nargs="?", help="explicit path to the ZIP package")
    parser.add_argument("--references", action="store_true", help="show local evidence used to pin the current tproxy rule")
    parser.add_argument("--approve", action="append", default=[], metavar="PATH=SHA256",
                        help="approve one exact path/hash pair for this run (repeatable)")
    args = parser.parse_args()
    for item in args.approve:
        name, sep, digest = item.partition("=")
        if not sep or not re.fullmatch(r"[0-9a-f]{64}", digest) or not name:
            parser.error(f"invalid --approve value: {item!r}")
        EXTRA_APPROVED[name] = digest
    if args.references:
        print("Box4 structural/tproxy reference: retained upstream source revision 6ff4307060d43dc7be0f1ffc599d9f78c951c18a and box4-build-controlled.")
        print("Release candidate: box4-update/box4_v5.2pre.zip; its official defaults match both retained source baselines by SHA-256.")
        print(f"Exact official default/template/rule files allowlisted: {len(OFFICIAL_DEFAULT_SHA256)}")
        print("Allowlisted paths and SHA-256 values:")
        for name, digest in sorted(OFFICIAL_DEFAULT_SHA256.items()):
            print(f"  {name} {digest}")
        print("Only exact path+hash matches are accepted; all other box/run content and private-state patterns remain rejected.")
        print("Reviewed patched box.tproxy SHA-256: " + T_PROXY_PATCHED_SHA256)
        print("Installer/webroot structures are checked conventionally; upstream tree fingerprints are not pinned.")
        return 0
    if not args.zip_path:
        parser.error("provide an explicit ZIP path")
    try:
        inspect_zip(args.zip_path)
        return 0
    except (QaError, zipfile.BadZipFile, OSError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
