"""Migrate the Box4 bundled sing-box config to the 1.15 DNS server format.

Targeted text edits keep comments, ordering and unrelated settings intact.
"""
import pathlib
import sys

SRC = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "core-adapt-work/box__sing-box__config.json")
DST = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else "core-adapt-work/config-migrated.json")

PAIRS = [
    (
        """      {
        "tag": "cloudflare",
        "address": "https://1.1.1.1/dns-query",
        "detour": "Proxy"
      },""",
        """      {
        "type": "https",
        "tag": "cloudflare",
        "server": "1.1.1.1",
        "detour": "Proxy"
      },""",
    ),
    (
        """      {
        "tag": "ali",
        "address": "https://223.6.6.6/dns-query",
        "detour": "direct"
      },""",
        """      {
        "type": "https",
        "tag": "ali",
        "server": "223.6.6.6",
        "detour": "direct"
      },""",
    ),
    (
        """      {
        "tag": "remote",
        "address": "fakeip"
      },""",
        """      {
        "type": "fakeip",
        "tag": "remote",
        "inet4_range": "198.18.0.0/15",
        "inet6_range": "fc00::/18"
      },""",
    ),
    (
        """      },
      {
        "tag": "block",
        "address": "rcode://success"
      }
    ],""",
        """      }
    ],""",
    ),
    (
        """        "action": "route-options",
        "server": "block",
        "disable_cache": true""",
        """        "action": "predefined",
        "rcode": "NOERROR\"""",
    ),
    (
        """    "rules": [
      {
        "outbound": "any",
        "server": "ali"
      },
      {
        "clash_mode": "Direct",""",
        """    "rules": [
      {
        "clash_mode": "Direct",""",
    ),
    (
        """    "independent_cache": true,
""",
        "",
    ),
    (
        """    "find_process": true,""",
        """    "default_domain_resolver": "ali",
    "find_process": true,""",
    ),
    (
        """    "fakeip": {
      "enabled": true,
      "inet4_range": "198.18.0.0/15",
      "inet6_range": "fc00::/18"
    },
""",
        "",
    ),
    # Keep the optional TUN example valid when its comments are removed.
    (
        """//       ]
//      "stack": "system",""",
        """//       ],
//      "stack": "system",""",
    ),
    # 1.15: TUN no longer takes a stack option; sing-tun ships its own stack.
    (
        """//      "stack": "system",
""",
        "",
    ),
    # 1.15 cache write buffering is on by default but auto-flush is not;
    # without a flush interval an abrupt kill loses up to 1MB of cache.
    (
        """    "cache_file": {
      "enabled": true,
      "store_fakeip": true
    },""",
        """    "cache_file": {
      "enabled": true,
      "store_fakeip": true,
      "store_dns": true,
      "flush_interval": "1m"
    },""",
    ),
]


def main():
    text = SRC.read_text(encoding="utf-8")
    for old, new in PAIRS:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"expected exactly one match, found {count}:\n{old}")
        text = text.replace(old, new)
    DST.write_text(text, encoding="utf-8", newline="")
    print(f"wrote {DST}")


if __name__ == "__main__":
    main()
