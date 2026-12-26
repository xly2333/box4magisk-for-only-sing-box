#!/system/bin/sh

fetch_url() {
    local url="$1"

    if command_exists curl; then
        curl -fsSL --connect-timeout 20 --retry 2 "$url"
        return $?
    fi

    if command_exists wget; then
        wget -qO- "$url"
        return $?
    fi

    if command_exists busybox; then
        busybox wget -qO- "$url"
        return $?
    fi

    return 127
}

download_to_file() {
    local url="$1"
    local output="$2"

    if command_exists curl; then
        curl -fL --connect-timeout 20 --retry 2 -o "$output" "$url"
        return $?
    fi

    if command_exists wget; then
        wget -O "$output" "$url"
        return $?
    fi

    if command_exists busybox; then
        busybox wget -O "$output" "$url"
        return $?
    fi

    return 127
}

extract_zip_file() {
    local archive="$1"
    local output_dir="$2"

    if command_exists unzip; then
        unzip -oq "$archive" -d "$output_dir"
        return $?
    fi

    if command_exists busybox; then
        busybox unzip -oq "$archive" -d "$output_dir"
        return $?
    fi

    return 127
}

extract_gzip_to_file() {
    local archive="$1"
    local output_file="$2"

    if command_exists gzip; then
        gzip -dc "$archive" > "$output_file"
        return $?
    fi

    if command_exists gunzip; then
        gunzip -c "$archive" > "$output_file"
        return $?
    fi

    if command_exists busybox; then
        busybox gunzip -c "$archive" > "$output_file"
        return $?
    fi

    return 127
}

record_download_result() {
    local result_file="$1"
    local core="$2"
    local status="$3"
    local asset="$4"
    local message="$5"

    printf '%s|%s|%s|%s\n' "$core" "$status" "$asset" "$message" >> "$result_file"
}

github_latest_asset_url() {
    local repo="$1"
    local pattern="$2"
    local response url

    response="$(fetch_url "https://api.github.com/repos/${repo}/releases/latest")" || return 1
    url="$(printf '%s\n' "$response" \
        | grep -o '"browser_download_url":[[:space:]]*"[^"]*"' \
        | sed 's/.*"browser_download_url":[[:space:]]*"\([^"]*\)"/\1/' \
        | grep -E "$pattern" \
        | head -n 1)"

    [ -n "$url" ] || return 1
    printf '%s' "$url"
}

detect_download_arch() {
    local abi machine

    abi="$(getprop ro.product.cpu.abi 2>/dev/null)"
    machine="$(uname -m 2>/dev/null)"

    case "${abi}:${machine}" in
        arm64-v8a:*|*:aarch64|*:arm64)
            printf 'sing-box=arm64 mihomo=arm64-v8 xray=arm64-v8a'
            ;;
        armeabi-v7a:*|*:armv7l|*:armv8l|*:arm)
            printf 'sing-box=armv7 mihomo=armv7 xray=arm32-v7a'
            ;;
        x86_64:*|*:x86_64|*:amd64)
            printf 'sing-box=amd64 mihomo=amd64 xray=64'
            ;;
        x86:*|*:i686|*:i386)
            printf 'sing-box=386 mihomo=386 xray=32'
            ;;
        *)
            return 1
            ;;
    esac
}

install_file() {
    local source_file="$1"
    local target_file="$2"

    mkdir -p "$(dirname "$target_file")" || return 1
    cp "$source_file" "$target_file" || return 1
    chmod 700 "$target_file" || return 1
}

download_sing_box_core() {
    local tmp_dir="$1"
    local arch="$2"
    local output_bin="$3"
    local url archive extract_dir source_bin

    url="$(github_latest_asset_url "SagerNet/sing-box" ".*/sing-box-[^\"]*-android-${arch}\\.tar\\.gz$")" || return 1
    archive="${tmp_dir}/sing-box.tar.gz"
    extract_dir="${tmp_dir}/sing-box"

    mkdir -p "$extract_dir" || return 1
    download_to_file "$url" "$archive" || return 1
    tar -xzf "$archive" -C "$extract_dir" || return 1
    source_bin="$(find "$extract_dir" -type f -name sing-box | head -n 1)"
    [ -n "$source_bin" ] || return 1
    install_file "$source_bin" "$output_bin" || return 1
    printf '%s' "$url"
}

download_mihomo_core() {
    local tmp_dir="$1"
    local arch="$2"
    local output_bin="$3"
    local url archive

    url="$(github_latest_asset_url "MetaCubeX/mihomo" ".*/mihomo-android-${arch}-[^\"]*\\.gz$")" || return 1
    archive="${tmp_dir}/mihomo.gz"

    download_to_file "$url" "$archive" || return 1
    mkdir -p "$(dirname "$output_bin")" || return 1
    extract_gzip_to_file "$archive" "$output_bin" || return 1
    chmod 700 "$output_bin" || return 1
    printf '%s' "$url"
}

download_xray_core() {
    local tmp_dir="$1"
    local arch="$2"
    local output_bin="$3"
    local asset_dir="$4"
    local url archive extract_dir source_bin

    url="$(github_latest_asset_url "XTLS/Xray-core" ".*/Xray-android-${arch}\\.zip$")" || return 1
    archive="${tmp_dir}/xray.zip"
    extract_dir="${tmp_dir}/xray"

    mkdir -p "$extract_dir" || return 1
    download_to_file "$url" "$archive" || return 1
    extract_zip_file "$archive" "$extract_dir" || return 1
    source_bin="$(find "$extract_dir" -type f -name xray | head -n 1)"
    [ -n "$source_bin" ] || return 1
    install_file "$source_bin" "$output_bin" || return 1

    mkdir -p "$asset_dir" || return 1
    [ -f "${extract_dir}/geoip.dat" ] && cp "${extract_dir}/geoip.dat" "${asset_dir}/geoip.dat"
    [ -f "${extract_dir}/geosite.dat" ] && cp "${extract_dir}/geosite.dat" "${asset_dir}/geosite.dat"
    printf '%s' "$url"
}

kernel_feature_enabled() {
    local feature="$1"
    local config_name="CONFIG_${feature}"
    local module_name=""

    if [ -f /proc/config.gz ]; then
        if zcat /proc/config.gz 2>/dev/null | grep -qE "^${config_name}=[ym]$"; then
            return 0
        fi
    fi

    case "$feature" in
        IP_SET)                       module_name="ip_set" ;;
        NETFILTER_XT_SET)             module_name="xt_set" ;;
        NETFILTER_XT_MATCH_ADDRTYPE)  module_name="xt_addrtype" ;;
        NETFILTER_XT_TARGET_TPROXY)   module_name="xt_TPROXY" ;;
        IP6_NF_NAT)                   module_name="ip6table_nat" ;;
        IP6_NF_TARGET_REDIRECT)       module_name="xt_REDIRECT" ;;
    esac
    if [ -n "$module_name" ] && [ -d "/sys/module/$module_name" ]; then
        return 0
    fi

    [ -f /proc/config.gz ] && return 1
    return 2
}

feature_json() {
    local name="$1"
    local available="$2"
    local reason="$3"

    printf '{"available":%s,"reason":"%s"}' \
        "$available" \
        "$(json_escape "$reason")"
}

cmd_capabilities() {
    local ipset_cmd=true
    local config_gz=true
    local tproxy=true
    local ipset_kernel=true
    local xt_set=true
    local ip6_nat=true
    local ip6_redirect=true
    local cgroup_bpf=true
    local netfilter_bpf_link=true
    local cgroup2_mounted=false
    local ebpf_ready=false
    local tproxy_reason="ok"
    local cn_ip_reason="ok"
    local ipv6_redirect_reason="ok"
    local ebpf_reason="ok"

    if ! command_exists ipset; then
        ipset_cmd=false
    fi

    if [ ! -f /proc/config.gz ]; then
        config_gz=false
    fi

    if grep -q ' cgroup2 ' /proc/mounts 2>/dev/null; then
        cgroup2_mounted=true
    fi

    kernel_feature_enabled "NETFILTER_XT_TARGET_TPROXY" || {
        tproxy=false
        if [ "$config_gz" = true ]; then
            tproxy_reason="CONFIG_NETFILTER_XT_TARGET_TPROXY missing"
        else
            tproxy_reason="/proc/config.gz not available and xt_TPROXY module not loaded"
        fi
    }
    kernel_feature_enabled "IP_SET" || ipset_kernel=false
    kernel_feature_enabled "NETFILTER_XT_SET" || xt_set=false
    kernel_feature_enabled "IP6_NF_NAT" || ip6_nat=false
    kernel_feature_enabled "IP6_NF_TARGET_REDIRECT" || ip6_redirect=false
    kernel_feature_enabled "CGROUP_BPF" || cgroup_bpf=false
    kernel_feature_enabled "NETFILTER_BPF_LINK" || netfilter_bpf_link=false

    if [ "$ipset_kernel" != true ] || [ "$xt_set" != true ]; then
        if [ "$config_gz" = true ]; then
            cn_ip_reason="CONFIG_IP_SET or CONFIG_NETFILTER_XT_SET missing"
        else
            cn_ip_reason="/proc/config.gz not available and ip_set/xt_set modules not loaded"
        fi
    fi
    if [ "$ip6_nat" != true ] || [ "$ip6_redirect" != true ]; then
        if [ "$config_gz" = true ]; then
            ipv6_redirect_reason="CONFIG_IP6_NF_NAT or CONFIG_IP6_NF_TARGET_REDIRECT missing"
        else
            ipv6_redirect_reason="/proc/config.gz not available and ip6table_nat/xt_REDIRECT modules not loaded"
        fi
    fi

    if [ "$cgroup_bpf" = true ] && [ "$netfilter_bpf_link" = true ] && [ "$cgroup2_mounted" = true ]; then
        ebpf_ready=true
    else
        if [ "$cgroup2_mounted" != true ]; then
            ebpf_reason="cgroup2 filesystem not mounted"
        elif [ "$config_gz" != true ]; then
            ebpf_reason="/proc/config.gz not available"
        else
            ebpf_reason="CONFIG_CGROUP_BPF or CONFIG_NETFILTER_BPF_LINK missing"
        fi
    fi

    if [ "$ipset_cmd" != true ] && [ "$cn_ip_reason" = "ok" ]; then
        cn_ip_reason="ipset command not found"
    fi

    emit_ok "capabilities" "$(cat <<EOF
{"commands":{"ipset":$ipset_cmd},"kernel":{"config_gz":$config_gz,"tproxy":$tproxy,"ip_set":$ipset_kernel,"xt_set":$xt_set,"ip6_nf_nat":$ip6_nat,"ip6_nf_target_redirect":$ip6_redirect,"cgroup_bpf":$cgroup_bpf,"netfilter_bpf_link":$netfilter_bpf_link,"cgroup2":$cgroup2_mounted},"features":{"BYPASS_CN_IP":$(feature_json "BYPASS_CN_IP" "$( [ "$ipset_cmd" = true ] && [ "$ipset_kernel" = true ] && [ "$xt_set" = true ] && printf true || printf false )" "$cn_ip_reason"),"TPROXY":$(feature_json "TPROXY" "$tproxy" "$tproxy_reason"),"IPV6_REDIRECT":$(feature_json "IPV6_REDIRECT" "$( [ "$ip6_nat" = true ] && [ "$ip6_redirect" = true ] && printf true || printf false )" "$ipv6_redirect_reason"),"EBPF":$(feature_json "EBPF" "$ebpf_ready" "$ebpf_reason")}}
EOF
)"
}

cmd_mihomo_panel_url() {
    source_box_config

    local host port secret scheme external_controller panel_url
    host="${1:-127.0.0.1}"
    port="${2:-$clash_api_port}"
    secret="${3:-$clash_api_secret}"
    scheme="${4:-http}"
    external_controller="${scheme}://${host}:${port}"
    panel_url="https://yacd.metacubex.one/#/setup?hostname=$(json_escape "$host")&port=$(json_escape "$port")&secret=$(json_escape "$secret")&https=$( [ "$scheme" = "https" ] && printf true || printf false )"

    emit_ok "mihomo-panel-url" "{\"host\":\"$(json_escape "$host")\",\"port\":\"$(json_escape "$port")\",\"secret\":\"$(json_escape "$secret")\",\"external_controller\":\"$(json_escape "$external_controller")\",\"panel_url\":\"$panel_url\"}"
}

cmd_download_cores() {
    source_box_config

    local arch_map sing_box_arch mihomo_arch xray_arch tmp_dir result_file
    local ok_count=0 fail_count=0 json_results="" line core status asset message

    arch_map="$(detect_download_arch)" || emit_error "unsupported architecture: $(getprop ro.product.cpu.abi 2>/dev/null || uname -m 2>/dev/null)" "download-cores"
    sing_box_arch="$(printf '%s\n' "$arch_map" | sed -n 's/.*sing-box=\([^ ]*\).*/\1/p')"
    mihomo_arch="$(printf '%s\n' "$arch_map" | sed -n 's/.*mihomo=\([^ ]*\).*/\1/p')"
    xray_arch="$(printf '%s\n' "$arch_map" | sed -n 's/.*xray=\([^ ]*\).*/\1/p')"

    tmp_dir="$(mktemp -d /data/local/tmp/box4-download.XXXXXX 2>/dev/null || mktemp -d /tmp/box4-download.XXXXXX 2>/dev/null)" \
        || emit_error "failed to create temporary directory" "download-cores"
    result_file="${tmp_dir}/results.txt"
    : > "$result_file"
    trap 'rm -rf "$tmp_dir"' EXIT INT TERM

    if asset="$(download_sing_box_core "$tmp_dir" "$sing_box_arch" "${box_path}/bin/sing-box" 2>/dev/null)"; then
        record_download_result "$result_file" "sing-box" "ok" "$asset" "installed"
        ok_count=$((ok_count + 1))
    else
        record_download_result "$result_file" "sing-box" "error" "" "download failed"
        fail_count=$((fail_count + 1))
    fi

    if asset="$(download_mihomo_core "$tmp_dir" "$mihomo_arch" "${box_path}/bin/mihomo" 2>/dev/null)"; then
        record_download_result "$result_file" "mihomo" "ok" "$asset" "installed"
        ok_count=$((ok_count + 1))
    else
        record_download_result "$result_file" "mihomo" "error" "" "download failed"
        fail_count=$((fail_count + 1))
    fi

    if asset="$(download_xray_core "$tmp_dir" "$xray_arch" "${box_path}/bin/xray" "${box_path}/xray" 2>/dev/null)"; then
        record_download_result "$result_file" "xray" "ok" "$asset" "installed"
        ok_count=$((ok_count + 1))
    else
        record_download_result "$result_file" "xray" "error" "" "download failed"
        fail_count=$((fail_count + 1))
    fi

    while IFS='|' read -r core status asset message; do
        [ -n "$core" ] || continue
        [ -n "$json_results" ] && json_results="${json_results},"
        json_results="${json_results}\"$(json_escape "$core")\":{\"status\":\"$(json_escape "$status")\",\"asset\":\"$(json_escape "$asset")\",\"message\":\"$(json_escape "$message")\"}"
    done < "$result_file"

    if [ "$ok_count" -eq 0 ]; then
        emit_error "failed to download main cores" "download-cores"
    fi

    emit_ok "download-cores" "{\"arch\":{\"sing-box\":\"$(json_escape "$sing_box_arch")\",\"mihomo\":\"$(json_escape "$mihomo_arch")\",\"xray\":\"$(json_escape "$xray_arch")\"},\"installed\":$ok_count,\"failed\":$fail_count,\"results\":{${json_results}}}"
}
