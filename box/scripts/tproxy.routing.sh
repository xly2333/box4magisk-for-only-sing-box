#!/system/bin/sh

# Cleanup is retryable. Only explicit absence is benign. A permission error,
# a busy chain, or an unexplained failure must keep the snapshot for retry.
delete_rule() {
    local reason
    if [ "$DRY_RUN" = 1 ]; then
        "$@"
        return
    fi
    reason=$("$@" 2>&1) && return 0
    case "$reason" in
        *"Bad rule (does a matching rule exist in that chain?)"*|*"No chain/target/match by that name"*|\
        *"RTNETLINK answers: No such process"*|*"RTNETLINK answers: No such file or directory"*|\
        *"Error: ipv4: FIB table does not exist"*|*"Error: ipv6: FIB table does not exist"*)
            return 0 ;;
    esac
    log Error "Cleanup failed: $*"
    cleanup_failed=1
    return 1
}

setup_routing4() {
    log Info "Setting up routing rules for IPv4"

    delete_rule ip_rule del fwmark "$MARK_VALUE" table "$TABLE_ID" pref "$TABLE_ID" || return 1
    ip_rule add fwmark "$MARK_VALUE" table "$TABLE_ID" pref "$TABLE_ID" || {
        log Error "Failed to add IPv4 routing rule"
        return 1
    }
    routing4=1
    ip_route replace local 0.0.0.0/0 dev lo table "$TABLE_ID" || {
        log Error "Failed to add IPv4 route"
        return 1
    }

    route4=1
    log Debug "[EXEC] echo 1 > /proc/sys/net/ipv4/ip_forward"
    if [ "$DRY_RUN" = 0 ]; then
        local old
        read -r old < /proc/sys/net/ipv4/ip_forward || return 1
        echo 1 > /proc/sys/net/ipv4/ip_forward || return 1
        previous4="$old"
    fi

    log Info "IPv4 routing setup completed"
}

setup_routing6() {
    log Info "Setting up routing rules for IPv6"

    delete_rule ip6_rule del fwmark "$MARK_VALUE6" table "$TABLE_ID" pref "$TABLE_ID" || return 1
    ip6_rule add fwmark "$MARK_VALUE6" table "$TABLE_ID" pref "$TABLE_ID" || {
        log Error "Failed to add IPv6 routing rule"
        return 1
    }
    routing6=1
    ip6_route replace local ::/0 dev lo table "$TABLE_ID" || {
        log Error "Failed to add IPv6 route"
        return 1
    }

    route6=1
    log Debug "[EXEC] echo 1 > /proc/sys/net/ipv6/conf/all/forwarding"
    if [ "$DRY_RUN" = 0 ]; then
        local old
        read -r old < /proc/sys/net/ipv6/conf/all/forwarding || return 1
        echo 1 > /proc/sys/net/ipv6/conf/all/forwarding || return 1
        previous6="$old"
    fi

    log Info "IPv6 routing setup completed"
}

cleanup_chain() {
    local family="$1" cleanup_failed=0
    local mode="$2"
    local suffix=""
    local cmd="iptables"
    local dns_redirect="${DNS4_REDIRECT:-1}"

    if [ "$family" = "6" ]; then
        suffix="6"
        cmd="ip6tables"
        dns_redirect="${DNS6_REDIRECT:-1}"
    fi

    local mode_name="$mode"
    if [ "$mode" = "tproxy" ]; then
        mode_name="TPROXY"
    else
        mode_name="REDIRECT"
    fi

    log Info "Cleaning up $mode_name chains for IPv${family}"

    local table="mangle"
    if [ "$mode" = "redirect" ]; then
        table="nat"
    fi

    # Remove from main chains (symmetric with setup)
    if [ "$PROXY_TCP" -eq 1 ]; then
        delete_rule $cmd -t "$table" -D PREROUTING -p tcp -j "PROXY_PREROUTING$suffix"
        delete_rule $cmd -t "$table" -D OUTPUT -p tcp -j "PROXY_OUTPUT$suffix"
    fi
    if [ "$PROXY_UDP" -eq 1 ] || [ "$mode" = "redirect" ]; then
        delete_rule $cmd -t "$table" -D PREROUTING -p udp -j "PROXY_PREROUTING$suffix"
        delete_rule $cmd -t "$table" -D OUTPUT -p udp -j "PROXY_OUTPUT$suffix"
    fi

    # Define chains based on family
    local chains="PROXY_PREROUTING$suffix PROXY_OUTPUT$suffix DIVERT$suffix PROXY_IP$suffix BYPASS_IP$suffix BYPASS_INTERFACE$suffix PROXY_INTERFACE$suffix DNS_HIJACK_PRE$suffix DNS_HIJACK_OUT$suffix APP_CHAIN$suffix MAC_CHAIN$suffix"

    # Clean up chains
    for c in $chains; do
        delete_rule $cmd -t "$table" -F "$c"
        delete_rule $cmd -t "$table" -X "$c"
    done

    # Remove DNS rules if applicable
    if [ "$mode" = "tproxy" ] && [ "$DNS_HIJACK_ENABLE" -eq 2 ] && [ "$dns_redirect" = 1 ]; then
        if [ "$PROXY_MOBILE" -eq 1 ]; then
            delete_rule $cmd -t nat -D PREROUTING -i "$MOBILE_INTERFACE" -j "NAT_DNS_HIJACK$suffix"
        fi
        if [ "$PROXY_WIFI" -eq 1 ]; then
            delete_rule $cmd -t nat -D PREROUTING -i "$WIFI_INTERFACE" -j "NAT_DNS_HIJACK$suffix"
        fi
        if [ "$PROXY_USB" -eq 1 ]; then
            delete_rule $cmd -t nat -D PREROUTING -i "$USB_INTERFACE" -j "NAT_DNS_HIJACK$suffix"
        fi
        local interface
        if [ -n "$OTHER_PROXY_INTERFACES" ]; then
            for interface in $OTHER_PROXY_INTERFACES; do
                delete_rule $cmd -t nat -D PREROUTING -i "$interface" -j "NAT_DNS_HIJACK$suffix"
            done
        fi
        delete_rule $cmd -t nat -D OUTPUT -p udp --dport 53 -m owner --uid-owner "$CORE_USER" --gid-owner "$CORE_GROUP" -j ACCEPT
        delete_rule $cmd -t nat -D OUTPUT -p tcp --dport 53 -m owner --uid-owner "$CORE_USER" --gid-owner "$CORE_GROUP" -j ACCEPT
        delete_rule $cmd -t nat -D OUTPUT -j "NAT_DNS_HIJACK$suffix"
        delete_rule $cmd -t nat -F "NAT_DNS_HIJACK$suffix"
        delete_rule $cmd -t nat -X "NAT_DNS_HIJACK$suffix"
    fi

    return "$cleanup_failed"
}

cleanup_routing4() {
    log Info "Cleaning up IPv4 routing rules"

    if [ "$routing4" = 1 ]; then
        delete_rule ip_rule del fwmark "$MARK_VALUE" table "$TABLE_ID" pref "$TABLE_ID" && routing4=0
    fi
    if [ "$route4" = 1 ]; then
        delete_rule ip_route del local 0.0.0.0/0 dev lo table "$TABLE_ID" && route4=0
    fi

    if [ "$DRY_RUN" = 0 ] && [ -n "$previous4" ]; then
        echo "$previous4" > /proc/sys/net/ipv4/ip_forward && previous4="" || cleanup_failed=1
    fi

    return "$cleanup_failed"
}

cleanup_routing6() {
    log Info "Cleaning up IPv6 routing rules"

    if [ "$routing6" = 1 ]; then
        delete_rule ip6_rule del fwmark "$MARK_VALUE6" table "$TABLE_ID" pref "$TABLE_ID" && routing6=0
    fi
    if [ "$route6" = 1 ]; then
        delete_rule ip6_route del local ::/0 dev lo table "$TABLE_ID" && route6=0
    fi

    if [ "$DRY_RUN" = 0 ] && [ -n "$previous6" ]; then
        echo "$previous6" > /proc/sys/net/ipv6/conf/all/forwarding && previous6="" || cleanup_failed=1
    fi

    return "$cleanup_failed"
}

cleanup_ipset() {
    if [ "$BYPASS_CN_IP" -eq 0 ]; then
        log Debug "CN IP bypass is disabled, ipset cleanup skipped"
        return 0
    fi

    log Debug "[EXEC] ipset destroy cnip"
    log Debug "[EXEC] ipset destroy cnip6"
    if [ "$DRY_RUN" -eq 0 ]; then
        ipset destroy cnip 2> /dev/null || true
        ipset destroy cnip6 2> /dev/null || true
        log Info "ipset 'cnip' and 'cnip6' destroyed"
    fi
}

# This rule blocks local access to tproxy-port to prevent traffic loopback.
block_loopback_traffic() {
    [ "${cleanup_failed+x}" = x ] || cleanup_failed=0
    case "$1" in
        enable)
            ip6tables -t filter -A OUTPUT -d ::1 -p tcp -m owner --uid-owner "$CORE_USER" --gid-owner "$CORE_GROUP" -m tcp --dport "$PROXY_TCP_PORT" -j REJECT || return 1
            loopback6=1
            iptables -t filter -A OUTPUT -d 127.0.0.1 -p tcp -m owner --uid-owner "$CORE_USER" --gid-owner "$CORE_GROUP" -m tcp --dport "$PROXY_TCP_PORT" -j REJECT || return 1
            loopback4=1
            ;;
        disable)
            if [ "$loopback6" = 1 ]; then
                delete_rule ip6tables -t filter -D OUTPUT -d ::1 -p tcp -m owner --uid-owner "$CORE_USER" --gid-owner "$CORE_GROUP" -m tcp --dport "$PROXY_TCP_PORT" -j REJECT && loopback6=0
            fi
            if [ "$loopback4" = 1 ]; then
                delete_rule iptables -t filter -D OUTPUT -d 127.0.0.1 -p tcp -m owner --uid-owner "$CORE_USER" --gid-owner "$CORE_GROUP" -m tcp --dport "$PROXY_TCP_PORT" -j REJECT && loopback4=0
            fi
            ;;
    esac
    return "$cleanup_failed"
}

block_quic() {
    case "$1" in
        enable)
            iptables -N BLOCK_QUIC || return 1
            quic4=1
            iptables -F BLOCK_QUIC || return 1
            if [ "$BYPASS_CN_IP" -eq 1 ]; then
                iptables -A BLOCK_QUIC -p udp --dport 443 -m set ! --match-set cnip dst -j REJECT || return 1
            else
                iptables -A BLOCK_QUIC -p udp --dport 443 -j REJECT || return 1
            fi
            iptables -I INPUT -j BLOCK_QUIC || return 1
            iptables -I FORWARD -j BLOCK_QUIC || return 1
            iptables -I OUTPUT -j BLOCK_QUIC || return 1

            if [ "$PROXY_IPV6" -eq 1 ]; then
                ip6tables -N BLOCK_QUIC6 || return 1
                quic6=1
                ip6tables -F BLOCK_QUIC6 || return 1
                if [ "$BYPASS_CN_IP" -eq 1 ]; then
                    ip6tables -A BLOCK_QUIC6 -p udp --dport 443 -m set ! --match-set cnip6 dst -j REJECT || return 1
                else
                    ip6tables -A BLOCK_QUIC6 -p udp --dport 443 -j REJECT || return 1
                fi
                ip6tables -I INPUT -j BLOCK_QUIC6 || return 1
                ip6tables -I FORWARD -j BLOCK_QUIC6 || return 1
                ip6tables -I OUTPUT -j BLOCK_QUIC6 || return 1
            fi
            log Info "QUIC traffic blocked"
            ;;
        disable)
            local chain
            for chain in INPUT FORWARD OUTPUT; do
                [ "$quic4" = 1 ] && delete_rule iptables -D "$chain" -j BLOCK_QUIC
                [ "$quic6" = 1 ] && delete_rule ip6tables -D "$chain" -j BLOCK_QUIC6
            done
            if [ "$quic4" = 1 ]; then
                delete_rule iptables -F BLOCK_QUIC
                delete_rule iptables -X BLOCK_QUIC && quic4=0
            fi
            if [ "$quic6" = 1 ]; then
                delete_rule ip6tables -F BLOCK_QUIC6
                delete_rule ip6tables -X BLOCK_QUIC6 && quic6=0
            fi
            return "$cleanup_failed"
            ;;
    esac
}
