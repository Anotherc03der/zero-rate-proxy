#!/bin/bash
# Multi-tunnel SOCKS pool: netns vpn1..3, each running sing-box with its own SNI front.
# Host reaches member N's SOCKS at 10.200.N.2:1080 (also published on 127.0.0.1:1184+N via socat-free DNAT).
set -euo pipefail
cd "${POOL_DIR:-/opt/vpn-pool}"
./gen-configs.sh

for i in 1 2 3; do
    ns="vpn$i"; veth_h="veth${i}h"; veth_n="veth${i}n"
    ip netns add "$ns" 2>/dev/null || true
    ip link add "$veth_h" type veth peer name "$veth_n" 2>/dev/null || true
    ip link set "$veth_n" netns "$ns"
    ip addr add "10.200.$i.1/30" dev "$veth_h" 2>/dev/null || true
    ip link set "$veth_h" up
    ip netns exec "$ns" ip addr add "10.200.$i.2/30" dev "$veth_n" 2>/dev/null || true
    ip netns exec "$ns" ip link set lo up
    ip netns exec "$ns" ip link set "$veth_n" up
    ip netns exec "$ns" ip route add default via "10.200.$i.1" 2>/dev/null || true
    # NAT so the tunnel client in the netns can reach out via host wlan0
    iptables -t nat -C POSTROUTING -s "10.200.$i.0/30" -j MASQUERADE 2>/dev/null || \
        iptables -t nat -A POSTROUTING -s "10.200.$i.0/30" -j MASQUERADE
    sysctl -w net.ipv4.ip_forward=1 >/dev/null
    # host-side convenience: 127.0.0.1:1184+i -> member SOCKS
    iptables -t nat -C OUTPUT -p tcp -d 127.0.0.1 --dport "$((1184+i))" -j DNAT --to "10.200.$i.2:1080" 2>/dev/null || \
        iptables -t nat -A OUTPUT -p tcp -d 127.0.0.1 --dport "$((1184+i))" -j DNAT --to "10.200.$i.2:1080"
    # run the member tunnel
    pkill -f "sing-box.*vpn$i.json" 2>/dev/null || true
    ip netns exec "$ns" nohup /usr/local/bin/sing-box run \
        -c "${POOL_DIR:-/opt/vpn-pool}/conf/vpn$i.json" \
        > "${POOL_DIR:-/opt/vpn-pool}/vpn$i.log" 2>&1 &
    echo "vpn$i up (front=$(basename $(ls ${POOL_DIR:-/opt/vpn-pool}/conf/vpn$i.json)) socks=127.0.0.1:$((1184+i)))"
done
echo "pool ready: socks5://127.0.0.1:1185 :1186 :1187"
