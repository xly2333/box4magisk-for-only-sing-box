#!/system/bin/sh

module_dir="/data/adb/modules/box4"

[ -n "$(magisk -v | grep lite)" ] && module_dir=/data/adb/lite_modules/box4

scripts=$(realpath "$0")
scripts_dir=$(dirname "${scripts}")

. "${scripts_dir}/box.config"

mkdir -p "${run_path}"

wait_until_login() {
    # we doesn't have the permission to rw "/sdcard" before the user unlocks the screen
    local test_file="/sdcard/Android/.BOX4TEST"
    local wait_timeout="${LOGIN_WAIT_TIMEOUT:-120}"
    local wait_count=0
    case "$wait_timeout" in ''|*[!0-9]*) wait_timeout=120 ;; esac

    true 2>/dev/null > "${test_file}"
    while [ ! -f "${test_file}" ] && [ "${wait_count}" -lt "${wait_timeout}" ]; do
        sleep 1
        true 2>/dev/null > "${test_file}"
        wait_count=$((wait_count + 1))
    done
    if [ ! -f "${test_file}" ]; then
        printf '%s [Warn]: timed out waiting for /sdcard to become writable after %ss\n' "$(date '+%Y-%m-%d %H:%M:%S')" "${wait_timeout}" >> "${run_path}/run.log"
    else
        rm -f "${test_file}"
    fi

    local need_list=0 file
    if (
        [ -f "$scripts_dir/tproxy.conf" ] && . "$scripts_dir/tproxy.conf"
        case "${PROXY_MODE-0}:${APP_PROXY_ENABLE:-0}:${APP_PROXY_MODE:-blacklist}" in
            [012]:1:whitelist) apps="$PROXY_APPS_LIST" ;;
            [012]:1:blacklist) apps="$BYPASS_APPS_LIST" ;;
            *) exit 1 ;;
        esac
        case "$apps" in *[![:space:]]*) exit 0 ;; *) exit 1 ;; esac
    ); then
        need_list=1
    fi
    wait_count=0
    for file in /data/system/packages.xml /data/system/packages.list; do
        [ "$file" != /data/system/packages.list ] || [ "$need_list" = 1 ] || break
        while { [ ! -s "$file" ] || [ ! -r "$file" ]; } && [ "$wait_count" -lt "$wait_timeout" ]; do
            sleep 1
            wait_count=$((wait_count + 1))
        done
        if [ ! -s "$file" ] || [ ! -r "$file" ]; then
            printf '%s [Warn]: timed out waiting for %s after %ss\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$file" "$wait_timeout" >> "$run_path/run.log"
            [ "$file" != /data/system/packages.list ] || return 1
        fi
    done
    return 0
}

if [ ! -f "${box_path}/manual" ] && [ ! -f "${module_dir}/disable" ]; then
    if [ -f "${run_path}/run.log" ]; then
        mv -f "${run_path}/run.log" "${run_path}/run.log.bak"
    fi

    wait_until_login || exit 1
    [ ! -f "$box_path/manual" ] && [ ! -f "$module_dir/disable" ] || exit 0
    "$scripts_dir/box.service" start --with-proxy >/dev/null 2>> "$run_path/run.log" || exit 1
fi
