"""Check a migrated config's commented TUN example without changing the source.

Usage: python -I verify_tun_example.py --config CONFIG --sing-box BINARY
Only the extracted inbound is checked. A minimal direct route avoids the full
config's remote rule sets, UI, cache and platform-specific tproxy resources.
This checks configuration validity; it does not start a TUN interface.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile


COMMENTED_OBJECT = re.compile(
    r"^[ \t]*//[ \t]*\{[ \t]*\r?\n"
    r"(?:^[ \t]*//[^\n]*\n)*?"
    r"^[ \t]*//[ \t]*\},?[ \t]*\r?$",
    re.MULTILINE,
)


def extract_tun(text):
    examples = []
    for match in COMMENTED_OBJECT.finditer(text):
        uncommented = re.sub(r"(?m)^[ \t]*//", "", match.group())
        if re.search(r'"type"\s*:\s*"tun"', uncommented):
            # Strip the array element's trailing comma, leaving its body intact
            # so malformed examples (including a missing address comma) fail.
            example = json.loads(uncommented.rstrip().removesuffix(","))
            if example.get("type") != "tun":
                raise ValueError("commented example must be a TUN inbound")
            examples.append(example)
    if len(examples) != 1:
        raise ValueError(f"expected exactly one commented TUN example, found {len(examples)}")
    return examples[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=pathlib.Path,
                        help="migrated JSONC config containing the commented TUN example")
    parser.add_argument("--sing-box", required=True, type=pathlib.Path,
                        help="sing-box binary to run (resolved before entering the sandbox)")
    args = parser.parse_args()
    source = args.config.resolve(strict=True)
    binary = args.sing_box.resolve(strict=True)
    tun = extract_tun(source.read_text(encoding="utf-8-sig"))
    config = {
        "log": {"disabled": True},
        "inbounds": [tun],
        "outbounds": [{"type": "direct", "tag": "direct"}],
        "route": {"auto_detect_interface": True, "final": "direct"},
    }
    with tempfile.TemporaryDirectory(prefix="box4-tun-check-") as temporary:
        directory = pathlib.Path(temporary)
        config_path = directory / "config.json"
        config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        version = subprocess.run([str(binary), "version"], cwd=directory,
                                 capture_output=True, text=True, encoding="utf-8",
                                 errors="replace", timeout=30, check=True)
        print(version.stdout.strip())
        result = subprocess.run(
            [str(binary), "check", "-D", str(directory), "-c", str(config_path)],
            cwd=directory, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=60,
        )
        if result.stdout:
            print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)
        if result.returncode:
            raise ValueError(f"sing-box check exited with {result.returncode}")
    print(f"PASS: commented TUN example from {source}")
    print("PASS: sing-box check with an isolated minimal direct route (temporary files removed)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
