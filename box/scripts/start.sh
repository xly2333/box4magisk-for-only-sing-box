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

    wait_count=0
    while [ ! -f "/data/system/packages.xml" ] && [ "${wait_count}" -lt "${wait_timeout}" ]; do
        sleep 1
        wait_count=$((wait_count + 1))
    done
    if [ ! -f "/data/system/packages.xml" ]; then
        printf '%s [Warn]: timed out waiting for /data/system/packages.xml after %ss\n' "$(date '+%Y-%m-%d %H:%M:%S')" "${wait_timeout}" >> "${run_path}/run.log"
        return 1
    fi
    return 0
}

if [ ! -f "${box_path}/manual" ] && [ ! -f "${module_dir}/disable" ]; then
    if [ -f "${run_path}/run.log" ]; then
        mv -f "${run_path}/run.log" "${run_path}/run.log.bak"
    fi

    wait_until_login || true
    [ ! -f "$box_path/manual" ] && [ ! -f "$module_dir/disable" ] || exit 0
    if ! "${scripts_dir}/box.service" start >> /dev/null 2>> "${run_path}/run.log"; then
        printf '%s [Error]: box.service start failed\n' "$(date '+%Y-%m-%d %H:%M:%S')" >> "${run_path}/run.log"
        exit 1
    fi
    if ! "${scripts_dir}/box.tproxy" -d "${scripts_dir}" start >> /dev/null 2>> "${run_path}/run.log"; then
        printf '%s [Error]: box.tproxy start failed, rolling back box.service\n' "$(date '+%Y-%m-%d %H:%M:%S')" >> "${run_path}/run.log"
        "${scripts_dir}/box.service" stop >> /dev/null 2>> "${run_path}/run.log" || true
        exit 1
    fi
fi
