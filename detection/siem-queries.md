# SIEM queries — zero-rating SNI abuse

Detection logic expressed for common platforms. Field names assume TLS
metadata is logged (Zeek `ssl.log`, Suricata EVE, firewall TLS inspection,
or carrier DPI exports).

## Elastic / KQL

```kql
# SNI claims zero-rated media, flow terminates on general-purpose cloud
tls.server_name : (*.youtube.com or *.snapchat.com)
and destination.as.organization.name : ("Google LLC" or "Amazon.com, Inc." or "Cloudflare, Inc.")
and not destination.ip : <youtube-serving-ip-ranges>
```

```kql
# WebSocket upgrade observed on a media SNI (edge/inspection visibility)
tls.server_name : (*.youtube.com or *.snapchat.com)
and http.request.headers.Upgrade : "websocket"
```

```kql
# Sustained symmetric flow on media SNI
tls.server_name : (*.youtube.com or *.snapchat.com)
and network.bytes > 52428800
and event.duration > 600000000000
and [symmetry filter: |orig_bytes - resp_bytes| / total < 0.65]
```

## Splunk / SPL

```spl
index=tls (sni="*.youtube.com" OR sni="*.snapchat.com")
| eval symmetry = min(bytes_in, bytes_out) / max(bytes_in, bytes_out)
| where bytes > 52428800 AND duration > 600 AND symmetry > 0.35
| stats sum(bytes) AS total by src_ip, sni, dest_asn
| where total > 1073741824
```

```spl
index=proxy (sni="*.youtube.com" OR sni="*.snapchat.com")
(host="*.run.app" OR host="*.workers.dev" OR host="*.cloudfunctions.net")
```

## Carrier DPI / flow-export level

Aggregate per-subscriber over 24h on zero-rated SNIs:

1. `media_sni_hours` — daily hours of open flows on zero-rated SNIs.
   Human video usage rarely exceeds ~6h/day of a single continuous flow.
2. `zero_dns_ratio` — flow-hours on zero-rated SNIs divided by
   DNS lookups for those domains. Near-infinite ratio = client never
   actually resolves the claimed service.
3. `single_flow_dominance` — fraction of zero-rated bytes carried by the
   subscriber's single largest flow. Video apps parallelize; tunnels
   concentrate (>0.9 is a strong flag).

## TTL / stack-fingerprint layer (carrier DPI + flow export)

```spl
index=flow earliest=-1h
| stats dc(ttl) AS ttl_variants, count AS flows by src_ip
| where ttl_variants = 1 AND flows > 200
| eval note="zero TTL variance — mangle normalization signature"
```

```kql
// TTL claims mobile OS, passive fingerprint says desktop kernel
flow_logs
| where ip_ttl == 64
| join kind=inner (p0f_logs | where os_family != "iOS") on src_ip
| summarize flows=count() by src_ip, os_family, bin(timestamp, 30m)
| where flows > 50
```

```kql
// IPv6 silence on dual-stack subscriber (amputation signature)
dns_queries
| where subscriber in (subscribers_with_ipv4_flows)
| summarize aaaa=countif(qtype=="AAAA"), a=countif(qtype=="A") by subscriber
| where a > 500 and aaaa == 0
```

## Tuning notes

- Thresholds assume a consumer broadband base; raise `min_bytes` for
  heavy-user tiers to avoid flagging legitimate binge-watching.
- The **DNS-correlation signal has near-zero false positives** and is
  the cheapest to implement at carrier scale — prioritize it.
- Combine any two signals before throttling; all three for enforcement.
