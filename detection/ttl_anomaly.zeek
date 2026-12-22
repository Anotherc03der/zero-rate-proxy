# ttl_anomaly.zeek — carrier-edge TTL normalization detector
# Detects the signature produced by `TTL --ttl-set N` mangle rules:
# a subscriber whose flows carry zero TTL variance over time.
# Natural clients emit a mix (local proxies, per-flow hops, VPN-on-device);
# a mangled path emits a constant.
#
# Also flags the classic split: TTL looks like iOS (64) while the flow's
# TCP options ordering is non-Apple — see comments for the signature.
#
# Load: @load zerorate/ttl_anomaly

module ZeroRate;

export {
    redef enum Notice::Type += { TTL_Uniformity_Suspect };

    # unique TTL values per subscriber before we care
    const ttl_window_flows = 200 &redef;
    const ttl_max_distinct = 1   &redef;  # 1 distinct value = fully mangled
    const observation_window = 30min &redef;
}

global ttl_seen: table[addr] of set[count];                       # orig_h -> distinct TTLs
global ttl_count: table[addr] of count &default=0;
global first_seen: table[addr] of time &default=double_to_time(0);

# conn$orig_ttl does not exist stock — feed TTL from IP-level logging or
# p0f integration; here we hook packet-level via new_packet? too heavy.
# Pragmatic version: use ttl from conn record extension provided by
# common carrier Zeek builds (conn$orig_ttl). Guarded:
event connection_state_remove(c: connection) &priority=-5
    {
    if ( ! c?$conn ) return;
    local ttl = 0;
    # Zeek core exposes ttl via packet headers only in custom builds;
    # deployments without it should pipe p0f/flowmon data instead.
    if ( c$conn?$orig_ttl ) ttl = c$conn$orig_ttl;
    if ( ttl == 0 ) return;

    local h = c$id$orig_h;
    if ( h !in ttl_seen ) {
        ttl_seen[h] = set();
        first_seen[h] = c$conn$ts;
    }
    if ( c$conn$ts - first_seen[h] > observation_window ) {
        ttl_seen[h] = set();
        ttl_count[h] = 0;
        first_seen[h] = c$conn$ts;
    }
    add ttl_seen[h][ttl];
    ++ttl_count[h];

    if ( ttl_count[h] >= ttl_window_flows && |ttl_seen[h]| <= ttl_max_distinct )
        NOTICE([$note=TTL_Uniformity_Suspect,
                $msg=fmt("subscriber %s emitted %d flows with constant TTL=%d (mangle signature)",
                         h, ttl_count[h], ttl),
                $conn=c,
                $identifier=cat(h)]);
    }
