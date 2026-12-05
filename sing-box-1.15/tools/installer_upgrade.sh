# Embedded in customize.sh. POSIX syntax for Android ash/mksh.
# Stop Box4/ATP and sing-box before installing. On successful upgrade these
# rollback files contain the matching prior state: bin/sing-box.previous,
# sing-box/config.json.previous, sing-box/config.json.new.previous,
# scripts/box.config.previous and scripts/<service>.previous.
# Manual rollback: stop Box4/ATP and core; for each existing original use
# cp -p FILE.previous FILE.restore && chmod MODE FILE.restore && mv -f
# FILE.restore FILE. Restore core and matching config together. If no original
# existed, remove the newly installed file. Keep service and core stopped until
# the restore is complete; .previous files remain available after installer errors.

box4_preflight() {
  case "${ARCH:-$(uname -m)}" in
    arm64|aarch64) ;;
    *) abort "This package requires Android arm64 (ARCH=arm64 / uname=aarch64)" ;;
  esac
  command -v pidof >/dev/null 2>&1 || abort "pidof is required to check the running core"
  if pidof sing-box >/dev/null 2>&1; then
    abort "sing-box is running: stop Box4/ATP and sing-box, verify stopped, then retry"
  fi
}

box4_cleanup() {
  [ -z "$b4_core_stage" ] || rm -f "$b4_core_stage"
  [ -z "$b4_json_stage" ] || rm -f "$b4_json_stage"
  [ -z "$b4_config_stage" ] || rm -f "$b4_config_stage"
  [ -z "$b4_script_stage" ] || rm -rf "$b4_script_stage"
  for b4_record in $b4_backup_records; do
    b4_stage=${b4_record#*|}
    rm -f "$b4_stage" "$b4_stage.present" "$b4_stage.keep" "$b4_stage.hadprev" "$b4_stage.committed"
  done
  :
}

box4_abort() {
  box4_cleanup
  abort "$1; core/config payloads are retained or restored; successful rollback files end in .previous"
}

# Stage new rollback content and a copy of each existing .previous before any
# backup name is changed. Fixed Android paths contain no spaces.
box4_stage_backups() {
  b4_target=$1
  b4_stage=$(mktemp "$b4_target.previous.stage.XXXXXX") || return 1
  if [ -f "$b4_target" ]; then
    cp -p "$b4_target" "$b4_stage" || { rm -f "$b4_stage"; return 1; }
    : > "$b4_stage.present" || { rm -f "$b4_stage"; return 1; }
  fi
  if [ -f "$b4_target.previous" ]; then
    if ! cp -p "$b4_target.previous" "$b4_stage.keep"; then
      rm -f "$b4_stage" "$b4_stage.present" "$b4_stage.keep"
      return 1
    fi
    : > "$b4_stage.hadprev" || { rm -f "$b4_stage" "$b4_stage.present" "$b4_stage.keep"; return 1; }
  fi
  b4_backup_records="$b4_backup_records $b4_target|$b4_stage"
}

box4_restore_previous_set() {
  b4_restore_failed=0
  for b4_record in $b4_backup_committed; do
    b4_target=${b4_record%%|*}
    b4_stage=${b4_record#*|}
    if [ -f "$b4_stage.hadprev" ]; then
      if ! cp -p "$b4_stage.keep" "$b4_target.previous.restore.$$" || ! mv -f "$b4_target.previous.restore.$$" "$b4_target.previous"; then
        b4_restore_failed=1
      fi
    elif [ -f "$b4_stage.committed" ] && ! rm -f "$b4_target.previous"; then
      b4_restore_failed=1
    fi
  done
  if [ "$b4_restore_failed" -eq 0 ]; then
    b4_backup_committed=
  fi
  return "$b4_restore_failed"
}

box4_commit_backup_set() {
  b4_backup_committed=
  for b4_record in $b4_backup_records; do
    b4_target=${b4_record%%|*}
    b4_stage=${b4_record#*|}
    # Track before replacement so even a failed rename restores the old backup.
    b4_backup_committed="$b4_backup_committed $b4_target|$b4_stage"
    if [ -f "$b4_stage.present" ]; then
      mv -f "$b4_stage" "$b4_target.previous" || { box4_restore_previous_set; return 1; }
      : > "$b4_stage.committed" || { box4_restore_previous_set; return 1; }
    else
      rm -f "$b4_target.previous" || { box4_restore_previous_set; return 1; }
      : > "$b4_stage.committed" || { box4_restore_previous_set; return 1; }
    fi
  done
  # Keep the prior generation staged until every live rename has succeeded.
}

box4_restore_live() {
  if [ -f "$1.previous" ]; then
    b4_restore_stage=$(mktemp "$1.restore.XXXXXX") || abort "Restore staging failed; manually restore $1.previous"
    cp -p "$1.previous" "$b4_restore_stage" && mv -f "$b4_restore_stage" "$1" || abort "Restore failed; manually restore $1.previous"
  else
    rm -f "$1" || abort "Restore cleanup failed for $1"
  fi
}

box4_restore_scripts() {
  for b4_path in $b4_committed_scripts; do
    box4_restore_live "$b4_path"
  done
  b4_committed_scripts=
}

box4_fail() {
  # Callers restore live files from the just-committed snapshots first; only
  # then put the older .previous generation back in place.
  if ! box4_restore_previous_set; then
    abort "$1; prior backup restore failed; retain .previous.stage.* recovery files and keep Box4/ATP stopped"
  fi
  box4_cleanup
  abort "$1; live files and prior .previous backups retained or restored; keep Box4/ATP stopped"
}

box4_upgrade() {
  b4_box=/data/adb/box
  b4_core="$b4_box/bin/sing-box"
  b4_json="$b4_box/sing-box/config.json"
  b4_new="$b4_box/sing-box/config.json.new"
  b4_config="$b4_box/scripts/box.config"
  b4_core_stage= b4_json_stage= b4_config_stage= b4_script_stage=
  b4_backup_records= b4_backup_committed= b4_committed_scripts=
  mkdir -p "$b4_box/bin" "$b4_box/sing-box" "$b4_box/scripts" || box4_fail "Directory creation failed"

  # Stage core, merged shell configuration, JSON and service scripts first.
  b4_core_stage=$(mktemp "$b4_core.install.XXXXXX") || box4_fail "Core staging failed"
  cp "$MODPATH/box/bin/sing-box" "$b4_core_stage" || box4_fail "Core copy failed"
  chmod 0700 "$b4_core_stage" || box4_fail "Core chmod failed"

  b4_config_stage=$(mktemp "$b4_config.install.XXXXXX") || box4_fail "box.config staging failed"
  cat "$MODPATH/box/scripts/box.config" > "$b4_config_stage" || box4_fail "Default box.config copy failed"
  if [ -f "$b4_config" ]; then
    printf '\n# Original user configuration follows; assignments override defaults.\n' >> "$b4_config_stage" || box4_fail "box.config separator failed"
    cat "$b4_config" >> "$b4_config_stage" || box4_fail "User box.config copy failed"
  fi
  chmod 0700 "$b4_config_stage" || box4_fail "box.config chmod failed"

  b4_json_target="$b4_json"
  if [ -f "$b4_json" ]; then
    if command -v cmp >/dev/null 2>&1 && cmp -s "$b4_json" "$MODPATH/config.json.legacy"; then
      : # Migrate only a byte-exact untouched upstream default.
    else
      b4_json_target="$b4_new"
    fi
  fi
  b4_json_stage=$(mktemp "$b4_json_target.install.XXXXXX") || box4_fail "JSON staging failed"
  cp "$MODPATH/box/sing-box/config.json" "$b4_json_stage" || box4_fail "JSON copy failed"
  chmod 0644 "$b4_json_stage" || box4_fail "JSON chmod failed"

  b4_script_stage=$(mktemp -d "$b4_box/scripts/.box4-install.XXXXXX") || box4_fail "Service staging failed"
  for b4_script in "$MODPATH"/box/scripts/*; do
    [ "${b4_script##*/}" = box.config ] && continue
    cp -p "$b4_script" "$b4_script_stage/${b4_script##*/}" || box4_fail "Service staging copy failed: $b4_script"
  done

  # Prepare all rollback files before touching any live file or old backup.
  box4_stage_backups "$b4_core" || box4_fail "Core backup staging failed"
  box4_stage_backups "$b4_json" || box4_fail "Config backup staging failed"
  if [ "$b4_json_target" = "$b4_new" ]; then
    box4_stage_backups "$b4_new" || box4_fail "Template backup staging failed"
  fi
  box4_stage_backups "$b4_config" || box4_fail "box.config backup staging failed"
  for b4_script in "$b4_script_stage"/*; do
    [ -f "$b4_script" ] || continue
    box4_stage_backups "$b4_box/scripts/${b4_script##*/}" || box4_fail "Service backup staging failed"
  done

  # Refuse a core that started while staging. Stop Box4/ATP for the full run.
  if pidof sing-box >/dev/null 2>&1; then
    box4_fail "sing-box started during installation; stop Box4/ATP and retry"
  fi
  box4_commit_backup_set || box4_fail "Backup commit failed; prior .previous files restored"

  # Replace script files atomically per destination; recover prior scripts if a
  # later service/config/core rename fails. Each rename stays in one filesystem.
  for b4_script in "$b4_script_stage"/*; do
    [ -f "$b4_script" ] || continue
    b4_script_dest="$b4_box/scripts/${b4_script##*/}"
    if mv -f "$b4_script" "$b4_script_dest"; then
      b4_committed_scripts="$b4_committed_scripts $b4_script_dest"
    else
      box4_restore_scripts
      box4_fail "Service script rename failed: $b4_script_dest"
    fi
  done
  if ! mv -f "$b4_json_stage" "$b4_json_target"; then
    box4_restore_scripts
    box4_fail "JSON rename failed"
  fi
  b4_json_stage=
  if ! mv -f "$b4_config_stage" "$b4_config"; then
    box4_restore_live "$b4_json_target"
    box4_restore_scripts
    box4_fail "box.config rename failed"
  fi
  b4_config_stage=
  if ! mv -f "$b4_core_stage" "$b4_core"; then
    box4_restore_live "$b4_json_target"
    box4_restore_live "$b4_config"
    box4_restore_scripts
    box4_fail "Core rename failed"
  fi
  b4_core_stage=
  b4_backup_committed=
  box4_cleanup
  ui_print "- Bundled arm64 sing-box installed; prior core/config rollback copies use .previous"
  ui_print "- Stop Box4/ATP and sing-box before install; keep stopped until install completes"
  if [ "$b4_json_target" = "$b4_new" ]; then
    ui_print "- Existing JSON preserved; merge config.json.new before starting the new core"
  fi
}

# Runs before service-dir creation, unzip, or mutation of the installed tree.
box4_preflight
