# Carrier-edge evasion mechanisms — catalog and countermeasures

A complete implementation of a carrier-policy evasion stack exercises
**eight distinct mechanism families**, not just SNI spoofing. Each layer
defeats a different detection primitive — and each leaves a residual
fingerprint. This document maps mechanism → detection → counter-detection,
which is the actual arms race carriers and bypass builders are running.

## The layer map

| # | Layer | Detection it defeats | Mechanism |
|---|---|---|---|
| 1 | TLS SNI claim | zero-rated billing classification | claim `youtube.com` while Host-routing to relay |
| 2 | TLS fingerprint | client-stack identification (JA3/JA4) | uTLS fingerprint `ios` — ClientHello shaped like iPhone TLS |
| 3 | IP TTL | hop-count tether detection | `mangle POSTROUTING -j TTL --ttl-set 64` |
| 4 | TCP MSS/MTU | MTU signature, PMTUD blackhole | `TCPMSS --clamp-mss-to-pmtu` |
| 5 | IPv6 | stack/leak fingerprint | sysctl disable + AAAA-null dnsmasq + `ip6tables DROP` |
| 6 | OS connectivity probes | "limited network" sandboxing | gateway-hosted DoT on :853 answering Android/VR NetworkMonitor |
| 7 | Egress leak | traffic escaping tunnel on drop | killswitch chain allowing only front-domain IPs |
| 8 | Transport isolation | correlation across fronts | per-front netns + SOCKS pool (parallel redundancy) |

## Per-layer analysis

### 1. SNI claim (billing plane)
Covered in [ANALYSIS.md](ANALYSIS.md). The meter reads the claim; the
edge routes on `Host`. The classification gap is the entry point — the
layers below exist because SNI alone is not enough.

### 2. TLS fingerprint mimicry (uTLS)
`sing-box` can emit a ClientHello byte-identical to a chosen platform via
uTLS. `fingerprint: ios` produces iOS-Safari-shaped TLS: cipher order,
extension set, and GREASE placement matching Apple's stack rather than
Go's `crypto/tls`. Without it, a JA4 lookup would fingerprint the flow
as a Go binary claiming `youtube.com` — an instant flag.

**Residual:** the *ios* fingerprint mimics Safari's generic handshake —
the YouTube app's own ClientHello differs (different ALPN set, different
extension profile). JA4+ splits "iOS-shaped TLS" from "YouTube-app TLS."
Additionally, the reference config negotiates `alpn: http/1.1` — real
mobile clients on those SNIs negotiate h2/h3. ALPN is an unencrypted
fingerprint and this one is backwards.

### 3. TTL normalization (hop-count plane)
Carrier tether detection is the oldest trick in the book: a tethered
packet transits the hotspot, decrementing TTL by one — an iPhone-originated
flow arrives at the carrier with TTL 63, exposing the hop. Rewriting to
a uniform 64 on egress restores the "on-device" signature:

```sh
iptables -t mangle -A POSTROUTING -o <wan> -j TTL --ttl-set 64
```

**Residual — the fix is itself a signature.** A natural tetherless
subscriber emits a *mixture* of TTLs (apps hop through local proxies,
VPN on-device, per-flow variance). A subscriber whose every packet for
hours carries exactly TTL 64 with zero variance is statistically
abnormal — the normalization creates a fingerprint where variance was
expected.

**Residual two:** TTL mangle touches the IP header only. The TCP
options fingerprint is untouched — and OS families differ there
permanently: Linux emits `MSS,SACK,TS,NOP,WSCALE` while iOS emits
`MSS,NOP,WSCALE,NOP,NOP,TS,SACK,EOL`. Passive OS fingerprinting (p0f)
reads the mismatch instantly: *TTL claims iPhone, TCP options admit
Linux*.

### 4. MSS clamping (MTU plane)
Tunnels shrink effective MTU; unclamped paths depend on ICMP
Fragmentation-Needed reaching the client — which tunneled networks
routinely blackhole. `--clamp-mss-to-pmtu` rewrites SYN MSS to the
path MTU directly, bypassing PMTUD entirely.

**Residual:** clamping to the *tunnel* MTU produces MSS values that do
not match either the claimed platform or the carrier access bearer —
a `youtube.com` flow with MSS 1380 on an LTE path that advertises 1500
is a subtle but real anomaly under passive capture.

### 5. IPv6 suppression
Three coordinated controls: kernel disable on the AP, dnsmasq answering
AAAA with empty responses, `ip6tables` dropping both forwarded and
locally-originated v6. Prevents the tethered clients' native IPv6 stacks
from bypassing the IPv4-only controls entirely — and prevents AAAA leaks
revealing real client OS (iOS strongly prefers v6 via Happy Eyeballs 2).

**Residual — the absence is the tell.** On a modern dual-stack carrier
network, a client that *never* attempts IPv6 — no router solicitations,
no AAAA lookups, no HEv2 racing — is anomalous precisely because iOS
*always* tries. You cannot hide a stack by amputating part of it; you
can only make the amputation visible to anyone who counts what is
missing.

### 6. Connectivity-probe satisfaction
Mobile OSes do not trust the link layer: Android's `NetworkMonitor` and
VR headsets probe `gateway:853` (DNS-over-TLS) before declaring a
network usable. A hotspot without a DoT endpoint gets flagged "limited"
and traffic refuses to route. The original build ran a minimal DoT
shim on the gateway answering these probes — satisfying the probe
rather than evading it. Elegant: the OS vouches for the network it is
inside of.

**Residual:** the probe shim terminates with a self-signed certificate;
more importantly, the probe itself becomes observable — carriers can
spot that gateway:853 exists and behaves nonstandardly (timing, record
completeness). Advanced counters: compare DNS answers returned by the
gateway against expected carrier DNS — a shim proxying unusual upstream
has different answer latency and content than ISP DNS.

### 7. Killswitch (leak containment)
When the tunnel iface drops, the OUTPUT chain locks to loopback, LAN,
and the front domains only — the minimum surface needed to re-establish
the tunnel. Any other egress is dropped, preventing a window where
real-traffic leaks onto the metered path with unprotected fingerprints.

**Residual:** the killswitch itself is observable as a traffic cessation
pattern — a subscriber whose flows hard-stop rather than degrade on
path loss is behaving like a controlled egress, not an app. Subtle;
carrier-scale DPI can correlate.

### 8. Transport isolation (netns pool)
Three parallel tunnels in separate network namespaces, one per SNI
front, exposing SOCKS exits — if a front dies, clients rotate without
config changes, and per-front flows never share a connection.

**Residual:** three simultaneous fat flows to three different zero-rated
SNIs from one subscriber is itself an aggregation anomaly — the pool
trades fingerprint uniformity for redundancy.

## The composite lesson

Every evasion layer trades *one* fingerprint for *another*. TTL mangle
hides the hop but manufactures uniformity. uTLS hides Go's TLS but
wears the wrong app's TLS. IPv6 suppression hides the stack but leaves
an iOS-shaped absence. The arms race is not "hide vs detect" — it is
**which fingerprint you choose to present, and whether any detector is
looking at that specific plane**. Detection that spans planes —
`TTL×TCP-options`, `SNI×destination-ASN`, `ALPN×SNI` — is where these
techniques die, because faking the joint distribution is exponentially
harder than faking any marginal.
