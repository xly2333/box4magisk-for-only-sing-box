#!/sbin/sh

SKIPUNZIP=1
ASH_STANDALONE=1

if [ "$BOOTMODE" != true ] ; then
  abort "Error: Please install in Magisk Manager, KernelSU Manager or APatch"
fi

if [ "$KSU" = true ] && [ "$KSU_VER_CODE" -lt 10670 ] ; then
  abort "Error: Please update your KernelSU"
fi

if [ "$KSU" = true ] && [ "$KSU_VER_CODE" -lt 10683 ] ; then
  service_dir="/data/adb/ksu/service.d"
else
  service_dir="/data/adb/service.d"
fi

[ -n "$MODPATH" ] || abort "Error: missing module path"
mkdir -p "$service_dir" || abort "Error: cannot prepare service directory"

unzip -qo "${ZIPFILE}" -x 'META-INF/*' -d "$MODPATH" || abort "Error: module extraction failed"

if [ -d /data/adb/box ]; then
  live=/data/adb/box/scripts
  incoming="$MODPATH/box/scripts"
  mkdir -p "$live" || abort "Error: cannot prepare scripts directory"
  if [ -f "$live/box.config" ]; then
    cp -f "$live/box.config" "$live/box.config.bak" || abort "Error: box.config backup failed"
    # Keep the last value at the first assignment so derived paths see the selected core.
    # Preserve custom lines, then add defaults for newly introduced settings.
    awk -F= '
      FILENAME == ARGV[1] {
        if (/^[a-zA-Z_][a-zA-Z0-9_]*=/) {
          if ($1 in pos) { lines[pos[$1]] = $0; next }
          pos[$1] = n + 1
        }
        lines[++n] = $0
        next
      }
      /^[a-zA-Z_][a-zA-Z0-9_]*=/ && !($1 in pos) { lines[++n] = $0 }
      END { for (i = 1; i <= n; i++) print lines[i] }
    ' "$live/box.config.bak" "$incoming/box.config" > "$incoming/box.config.new" || abort "Error: box.config merge failed"
    sh -n "$incoming/box.config.new" || abort "Error: invalid merged box.config"
    mv -f "$incoming/box.config.new" "$incoming/box.config" || abort "Error: cannot stage box.config"
    ui_print "- Preserved box.config settings (backup: box.config.bak)"
  fi
  if [ -f "$live/tproxy.conf" ]; then
    cp -f "$live/tproxy.conf" "$live/tproxy.conf.bak" || abort "Error: tproxy.conf backup failed"
    mv -f "$incoming/tproxy.conf" "$incoming/tproxy.conf.default" || abort "Error: cannot stage tproxy template"
    # Match only the last literal r3 default. Do not execute user configuration.
    r3_list="::/128 ::1/128 ::ffff:0:0/96 100::/64 64:ff9b::/96 2001::/32 2001:10::/28 2001:20::/28 2001:db8::/32 2002::/16 fe80::/10 ff00::/8 2409:8000::/20 2408:8000::/20 240e::/18"
    merge_line=$(awk -v old="$r3_list" '
      /^[[:space:]]*BYPASS_IPv6_LIST=/ {
        line = 0
        value = $0
        sub(/^[[:space:]]*BYPASS_IPv6_LIST=/, "", value)
        sub(/[[:space:]]+#.*/, "", value)
        sub(/[[:space:]]+$/, "", value)
        if (value == "\"" old "\"" || value == "\047" old "\047") line = NR
      }
      END { if (line) print line }
    ' "$live/tproxy.conf.bak") || abort "Error: cannot inspect tproxy.conf"
    if [ -n "$merge_line" ]; then
      sed "${merge_line}s|240e::/18|240e::/18 fd7a:115c:a1e0::/48|" "$live/tproxy.conf.bak" > "$incoming/tproxy.conf" ||
        abort "Error: cannot merge IPv6 bypass list"
      sh -n "$incoming/tproxy.conf" || abort "Error: invalid merged tproxy.conf"
      ui_print "- Added Tailscale IPv6 bypass to r3 defaults"
    fi
    ui_print "- Preserved existing tproxy.conf (backup: tproxy.conf.bak, template: tproxy.conf.default)"
  fi
  cp -f "$incoming"/* "$live/" || abort "Error: script update failed"
  rm -rf "$MODPATH/box"
else
  mv "$MODPATH/box" /data/adb/ || abort "Error: box installation failed"
fi

if [ "$KSU" = true ] ; then
  sed -i 's/name=box4magisk/name=box4KernelSU/g' "$MODPATH/module.prop"
fi

if [ "$APATCH" = true ] ; then
  sed -i 's/name=box4magisk/name=box4APatch/g' "$MODPATH/module.prop"
fi

mkdir -p /data/adb/box/bin/ /data/adb/box/run/ || abort "Error: cannot prepare runtime directories"

mv -f "$MODPATH/box4_service.sh" "$service_dir/" || abort "Error: cannot install service"

rm -f "$MODPATH/customize.sh"

set_perm_recursive "$MODPATH" 0 0 0755 0644
set_perm_recursive /data/adb/box/ 0 0 0755 0644
set_perm_recursive /data/adb/box/scripts/ 0 0 0755 0700
set_perm_recursive /data/adb/box/bin/ 0 0 0755 0700

set_perm "$service_dir/box4_service.sh" 0 0 0700

# fix "set_perm_recursive /data/adb/box/scripts" not working on some phones.
chmod ugo+x /data/adb/box/scripts/*
# preserve execute permissions for sb-edit helper scripts/binaries if installed
chmod 0755 /data/adb/box/bin/sb-edit /data/adb/box/sbedit/ctl.sh /data/adb/box/sbedit/install.sh /data/adb/box/sbedit/sb-edit 2>/dev/null || true

for pid in $(pidof inotifyd) ; do
  if grep -q box.inotify /proc/${pid}/cmdline 2>/dev/null ; then
    kill ${pid}
  fi
done

inotifyd "/data/adb/box/scripts/box.inotify" "$MODPATH" > /dev/null 2>&1 &
