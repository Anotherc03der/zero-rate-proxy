#!/bin/bash
set -e
for i in 1 2 3; do
    pkill -f "sing-box.*vpn$i.json" 2>/dev/null || true
    iptables -t nat -D OUTPUT -p tcp -d 127.0.0.1 --dport "$((1084+i))" -j DNAT --to "10.200.$i.2:1080" 2>/dev/null || true
    iptables -t nat -D POSTROUTING -s "10.200.$i.0/30" -j MASQUERADE 2>/dev/null || true
    ip netns del "vpn$i" 2>/dev/null || true
    ip link del "veth${i}h" 2>/dev/null || true
done
echo "pool down"
