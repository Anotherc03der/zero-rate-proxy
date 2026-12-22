# Passive OS fingerprinting — the counter that survives TTL mangling

`iptables -j TTL` rewrites one field. The TCP options fingerprint is a
different plane entirely — and it cannot be mangled by stock netfilter.

## The split-brain signature

| Field | iOS native | Linux (tethered host) |
|---|---|---|
| TTL | 64 | mangle-set to 64 — *matches* |
| TCP options order | `MSS,NOP,WSCALE,NOP,NOP,TS,SACK,EOL` | `MSS,SACK,TS,NOP,WSCALE` |
| Window size / scale | iOS-specific wscale values | kernel-dependent |
| TCP timestamps | present | present (different cadence) |

TTL says "iPhone." Options say "Linux." **The joint field is the
signature** — no amount of header mangling reconciles them without
kernel-level TCP rewriting or full connection reorigination (which is
exactly what a TUN tunnel does — which is why fingerprint detection
only applies to the *direct-forwarded* path, not the tunneled path).

## Deploying p0f at carrier/ISP edge

```bash
p0f -i <uplink-iface> -o /var/log/p0f.log 'dst port 443 or dst port 80'
```

Key correlation queries against p0f output + flow TTL:

- `os=ios|macos` claim vs `link_type`/`uptime`/`quirks` mismatch —
  p0f emits `os=Linux` on the SYN while the TTL path shows 64 with zero
  decrement variance
- Clients whose p0f `os` field *changes* between flows over short windows
  (the tunnel client process fingerprint vs the tethered client behind it)
- `dist` field anomalies: p0f computes hop distance from TTL — a constant
  dist=0 for all subscriber flows is the mangle signature inverted

## Why this is the strongest single counter

TLS fingerprints can be mimicked (uTLS), TTL rewritten, SNI claimed —
but TCP options ordering is a **kernel behavior**, not a config. To
defeat it the operator must either reoriginate connections entirely
(full userspace TCP stack — TUN proxies do exactly this) or patch the
kernel TCP option emission — which pushes the evasion cost from
"one iptables line" to "custom kernel module." That cost asymmetry is
the defensive leverage point documented in `docs/EVASION-MECHANISMS.md`.
