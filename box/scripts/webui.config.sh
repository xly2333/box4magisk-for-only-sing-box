#!/system/bin/sh

require_key() {
    [ -n "$1" ] || emit_error "missing config key" "$2"
    validate_key_name "$1" "$2"
}

config_has_key() {
    local target_file
    target_file="$(config_file_for_key "$1")" || return 1
    grep -q "^$1=" "$target_file"
}

config_get_raw() {
    local target_file
    target_file="$(config_file_for_key "$1")" || return 1
    sed -n "s/^$1=//p" "$target_file" | tail -n 1
}

config_get_clean() {
    local value
    value="$(config_get_raw "$1")"
    case "$value" in
        \"*\")
            value="${value#\"}"
            value="${value%\"}"
            ;;
        \'*\')
            value="${value#\'}"
            value="${value%\'}"
            ;;
    esac
    printf '%s' "$value"
}

replace_config_line() {
    local target_file="$1"
    local key="$2"
    local replacement="$3"
    local tmp_file="${target_file}.tmp.$$"

    awk -v key="$key" -v replacement="$replacement" '
        index($0, key "=") == 1 {
            print replacement
            next
        }
        { print }
    ' "$target_file" > "$tmp_file" || emit_error "failed to update config" "config-write"

    mv "$tmp_file" "$target_file" || emit_error "failed to replace config" "config-write"
}

config_set() {
    local key="$1"
    local value="$2"
    local shell_quoted
    local target_file

    if [ "$key" = PROXY_MODE ]; then
        valid_proxy_mode "$value" || emit_error "Invalid PROXY_MODE" "config-write"
    fi
    require_key "$key" "set-config"
    target_file="$(config_file_for_key "$key")" || emit_error "unknown config key: $key" "set-config"

    shell_quoted="$(shell_quote_value "$value")"
    replace_config_line "$target_file" "$key" "${key}=${shell_quoted}"
}

config_set_numeric() {
    local key="$1"
    local value="$2"
    local target_file

    if [ "$key" = PROXY_MODE ]; then
        valid_proxy_mode "$value" || emit_error "Invalid PROXY_MODE" "config-write"
    fi
    require_key "$key" "set-number"
    target_file="$(config_file_for_key "$key")" || emit_error "unknown config key: $key" "set-number"
    case "$value" in
        ''|*[!0-9-]*)
            emit_error "numeric value required for $key" "set-number"
            ;;
    esac
    replace_config_line "$target_file" "$key" "${key}=${value}"
}

validate_toggle_request() {
    local key="$1"
    local value="$2"

    [ "$value" = "1" ] || return 0

    case "$key" in
        BYPASS_CN_IP)
            if ! command_exists ipset; then
                emit_error "ipset command not found, cannot enable BYPASS_CN_IP" "toggle"
            fi
            if ! kernel_feature_enabled "IP_SET"; then
                emit_error "kernel does not support CONFIG_IP_SET, cannot enable BYPASS_CN_IP" "toggle"
            fi
            if ! kernel_feature_enabled "NETFILTER_XT_SET"; then
                emit_error "kernel does not support CONFIG_NETFILTER_XT_SET, cannot enable BYPASS_CN_IP" "toggle"
            fi
            ;;
        PROXY_IPV6)
            source_tproxy_config
            if [ "$PROXY_MODE" = 2 ]; then
                if ! kernel_feature_enabled "IP6_NF_NAT"; then
                    emit_error "kernel does not support CONFIG_IP6_NF_NAT, cannot enable PROXY_IPV6 in REDIRECT mode" "toggle"
                fi
                if ! kernel_feature_enabled "IP6_NF_TARGET_REDIRECT"; then
                    emit_error "kernel does not support CONFIG_IP6_NF_TARGET_REDIRECT, cannot enable PROXY_IPV6 in REDIRECT mode" "toggle"
                fi
            fi
            ;;
    esac
}

cmd_set_config() {
    local key="$1"
    shift
    local value="$*"

    require_key "$key" "set-config"
    config_set "$key" "$value"

    emit_ok "set-config" "{\"key\":\"$(json_escape "$key")\",\"value\":\"$(json_escape "$(config_get_clean "$key")")\"}"
}

cmd_toggle() {
    local key="$1"
    local value="$2"

    case "$value" in
        0|1) ;;
        *) emit_error "toggle value must be 0 or 1" "toggle" ;;
    esac

    validate_toggle_request "$key" "$value"
    config_set_numeric "$key" "$value"
    emit_ok "toggle" "{\"key\":\"$(json_escape "$key")\",\"value\":$value}"
}

cmd_set_number() {
    local key="$1"
    local value="$2"

    [ -n "$value" ] || emit_error "missing numeric value" "set-number"
    config_set_numeric "$key" "$value"
    emit_ok "set-number" "{\"key\":\"$(json_escape "$key")\",\"value\":$value}"
}
