#!/bin/bash
# VPN kill switch watchdog.
# When a tunnel iface (tun0/utun420/wg0) is up, LAN+established may pass.
# When every tunnel is down, drop all egress except loopback, LAN, and the
# relay/VPN endpoint IPs needed to re-establish the tunnel.
set -u
CHAIN=KILLSWITCH
LAN_NETS="192.168.0.0/16 10.0.0.0/8 172.16.0.0/12"
TUN_IFACES="tun0 utun420 wg0"

ensure_chain() {
    iptables -N "$CHAIN" 2>/dev/null || true
    iptables -C OUTPUT -j "$CHAIN" 2>/dev/null || iptables -I OUTPUT 1 -j "$CHAIN"
    iptables -F "$CHAIN"
    # always allowed
    iptables -A "$CHAIN" -o lo -j ACCEPT
    iptables -A "$CHAIN" -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
    for n in $LAN_NETS; do iptables -A "$CHAIN" -d "$n" -j ACCEPT; done
    # tunnel ifaces always allowed
    for i in $TUN_IFACES; do iptables -A "$CHAIN" -o "$i" -j ACCEPT; done
    # allow egress to relay fronts so tunnels can reconnect
    for d in www.youtube.com m.youtube.com snapchat.com; do
        for ip in $(getent ahostsv4 "$d" | awk '{print $1}' | sort -u); do
            iptables -A "$CHAIN" -d "$ip" -j ACCEPT
        done
    done
}

tunnel_up() {
    for i in $TUN_IFACES; do ip link show "$i" 2>/dev/null | grep -q UP && return 0; done
    return 1
}

echo "[killswitch] armed"
while true; do
    ensure_chain
    if tunnel_up; then
        # tunnel up: chain ends with accept (pass everything not matched above)
        iptables -A "$CHAIN" -j ACCEPT
        echo "[killswitch] tunnel up, pass-through"
    else
        iptables -A "$CHAIN" -j DROP
        echo "[killswitch] tunnel DOWN, egress blocked"
    fi
    # re-check every 5s
    for _ in $(seq 1 5); do sleep 1; tunnel_up && break; done
done
