# zero-rate-proxy detector — Zeek
# Flags long-lived, volume-symmetric TLS flows whose SNI claims a
# zero-rated media domain. Real video streaming is bursty, asymmetric,
# and multi-flow; a tunnel is one steady bidirectional pipe.
#
# Load: zeek -i <iface> zerorate_tunnel.zeek  (or @load in local.zeek)

module ZeroRate;

export {
    # SNIs your carriers zero-rate — tune to the local sponsored-data set.
    const media_snis = /youtube\.com$/i | /snapchat\.com$/i &redef;

    # Thresholds: tunnels run far longer and far more symmetric than video.
    const min_duration   = 10min;      # sustained single flow
    const min_bytes      = 50MB;       # meaningful volume
    const symmetry_ratio = 0.35;       # min(resp/orig, orig/resp) — video is <0.1

    redef enum Notice::Type += { ZeroRate_Tunnel_Suspect };
}

event connection_state_remove(c: connection) &priority=-5
    {
    if ( ! c?$conn || ! c$conn?$service ) return;

    local svc = join_string_vec(c$conn$service, ",");
    if ( "ssl" !in svc && "SSL" !in svc ) return;
    if ( ! c?$ssl || ! c$ssl?$server_name ) return;
    if ( media_snis !in c$ssl$server_name ) return;

    local dur   = c$conn$duration;
    local obytes = c$conn$orig_bytes;
    local rbytes = c$conn$resp_bytes;

    if ( dur < min_duration ) return;
    if ( obytes + rbytes < min_bytes ) return;

    local lo  = (obytes < rbytes) ? obytes : rbytes;
    local hi  = (obytes < rbytes) ? rbytes : obytes;
    local sym = hi == 0 ? 0.0 : lo / hi;

    if ( sym < symmetry_ratio ) return;   # looks like real video: asymmetric

    NOTICE([$note=ZeroRate_Tunnel_Suspect,
            $msg=fmt("sustained symmetric TLS on zero-rated SNI %s (dur=%s up=%d dn=%d sym=%.2f)",
                     c$ssl$server_name, dur, obytes, rbytes, sym),
            $conn=c,
            $identifier=cat(c$id$orig_h)]);
    }
