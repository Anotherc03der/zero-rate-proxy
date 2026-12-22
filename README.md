<div align="center">

# zero-rate-proxy

**Every field the carrier's meter trusts is client-controlled.**

Security research on the carrier-edge trust boundary: a catalog of
eight evasion mechanism families (SNI claims, TLS fingerprinting, TTL
normalization, MSS clamping, IPv6 suppression, probe satisfaction,
leak containment, transport isolation), a VLESS-over-WebSocket
reference tunnel, and production-ready detection artifacts for
defenders.

![sing-box](https://img.shields.io/badge/sing--box-1.12%2B-30363d?style=flat-square&labelColor=30363d)
![platform](https://img.shields.io/badge/platform-linux%20%2B%20cloud%20run-30363d?style=flat-square&labelColor=30363d&logo=googlecloud&logoColor=c9d1d9)
![license](https://img.shields.io/badge/license-MIT-30363d?style=flat-square&labelColor=30363d)
![status](https://img.shields.io/badge/status-research-30363d?style=flat-square&labelColor=30363d)

</div>

---

> **TL;DR** — Carriers that zero-rate traffic by TLS `SNI` are trusting a
> client-controlled, unauthenticated field. When a multi-tenant CDN edge
> routes on the HTTP `Host` header instead, arbitrary tunneled traffic
> bills as free video. This repo demonstrates the primitive and ships the
> detection logic to catch it.

## Contents

- [The weakness](#the-weakness)
- [Reference architecture](#reference-architecture)
- [Repository contents](#repository-contents)
- [Detection & mitigation](#detection--mitigation-for-operators)
- [Related work](#related-work)

## The weakness

Mobile carriers implement zero-rating (sponsored data) by classifying
traffic early in the flow — most cheaply by the TLS ClientHello `SNI`
field. Two independent facts make that classification weak:

1. **SNI is client-controlled and unverified.** Nothing requires the name
   in the ClientHello to match where the bytes actually go. Billing
   pipelines that meter on SNI alone inherit whatever the client claims.
2. **CDN edges decouple SNI from routing.** Large frontends terminate TLS
   at a shared edge, then route internally on the HTTP `Host` header. A
   flow with `SNI = www.youtube.com` and `Host = <any service on the same
   edge>` is accepted by the edge and delivered to the Host-indicated
   service — while the carrier's meter sees only `youtube.com`.

Composed together, arbitrary tunneled traffic masquerades as zero-rated
traffic: the carrier bills nothing, the edge delivers to a relay, the
relay speaks a real proxy protocol to arbitrary destinations.

**Why it persists:** the routing plane and the billing plane evolved
separately and never agreed on a shared definition of flow identity.
"Domain fronting is dead" was true at the TLS layer — the same primitive
survives one layer up, in Host-header routing on multi-tenant edges.

## Reference architecture

```mermaid
flowchart LR
    C["client<br/>sing-box tun0 + socks"]
    F["carrier meter<br/>zero-rated SNI"]
    E["CDN edge<br/>routes on Host header"]
    R["relay<br/>VLESS + WebSocket"]
    D(("destination"))

    C -->|"TLS SNI = zero-rated domain"| F
    F -->|"WS Host: relay"| E
    E --> R
    R --> D
```

The implementation deliberately uses ordinary protocols — VLESS over
WebSocket+TLS — because the weakness being demonstrated lives in the
*metering layer*, not the transport. Any TLS-wrapped protocol that can
express a custom `Host` header exercises the same classification gap.

## Repository contents

| Path | What it is |
|---|---|
| `00-server-relay/` | Reference relay: sing-box VLESS+WS inbound, nginx WS/HTTPUpgrade termination, decoy status site, Dockerfile, Cloud Run deploy script, [edge-front adapters](00-server-relay/fronts/) (Cloudflare Workers, Azure FD, Fastly) |
| `01-client-singbox/` | Reference client config: TUN + mixed SOCKS, split-routing rules |
| `02-tools/` | Front utilities — [`front-scan.sh`](02-tools/front-scan.sh) (probe candidate domains for Host-header fronting through the edge), [`front-watch.sh`](02-tools/front-watch.sh) (Clash-API failover across live fronts), [`gen-qr.sh`](02-tools/gen-qr.sh) (vless:// share links + QR codes per front profile) |
| `03-vpn-pool/` | Per-front network-namespace pool — one isolated sing-box per SNI front, exposed as `127.0.0.1:1185+` SOCKS lanes ([`up.sh`](03-vpn-pool/up.sh) / [`gen-configs.sh`](03-vpn-pool/gen-configs.sh) / [`down.sh`](03-vpn-pool/down.sh)) |
| `04-sys/` | Host evasion layer — [`hotspot-ap`](04-sys/hotspot-ap) (virtual-AP hotspot with TTL rewrite, MSS clamp, IPv6 amputation, captive-portal DoT answerer), [`dot-proxy`](04-sys/dot-proxy) (Android/VR NetworkMonitor :853 responder), [`killswitch.nft`](04-sys/killswitch.nft) + [`vpn-killswitch.sh`](04-sys/vpn-killswitch.sh) (egress lockdown), [`99-zero-rate.conf`](04-sys/99-zero-rate.conf) (BBR/sysctl profile), [`sing-box.service`](04-sys/sing-box.service) |
| `detection/` | **Defensive artifacts** — [Sigma rules](detection/sigma/) (backend-portable), [Suricata rules](detection/suricata.rules), a [Zeek script](detection/zerorate_tunnel.zeek), [SIEM queries](detection/siem-queries.md), [expected-output samples](detection/examples/) |
| `docs/ANALYSIS.md` | Technical analysis: the two-plane identity gap, metering failure modes, defensive model |
| `docs/EVASION-MECHANISMS.md` | **The full catalog** — eight evasion layers, each mechanism's residual fingerprint, and the plane-spanning detections that catch them |
| `control-plane/` | **Reference operator tooling** — [`zrtui`](control-plane/zrtui.py) realtime terminal dashboard (lane pool, services, traffic, killswitch, restart/shuffle actions), atomic mode switcher, three-tier nft killswitch, lane speed-racer |
| `scripts/validate.py` | CI validation: JSON configs, Sigma schema, no-secret-invariant |

Requires sing-box 1.12+
([upstream releases](https://github.com/SagerNet/sing-box/releases));
a `geoip.db` must be supplied by the user (MaxMind licensing forbids
redistribution). The configs document the technique; substitute your own
values.

## Detection & mitigation (for operators)

The weakness is cheap to close. Detection logic lives in
[`detection/`](detection/) as deployable artifacts; the signals below are
each independently weak and decisive in combination:

- **SNI / destination mismatch.** Zero-rated SNI terminating on a
  general-purpose cloud ASN (GCP/AWS/Cloudflare Workers) rather than the
  claimed service's serving infrastructure.
- **Host/SNI divergence at the edge.** The CDN edge sees both values;
  alerting on `Host` outside the SNI's service set is near-signature.
- **Client TLS fingerprint vs. claimed application.** A `youtube.com`
  ClientHello that does not JA4-fingerprint like Chrome or the YouTube
  app indicates a proxy client wearing the SNI.
- **WebSocket upgrade on a media SNI.** `101 Switching Protocols`
  against a hostname whose real traffic is H2/H3 video is anomalous —
  legit YouTube clients never open WS to `www.youtube.com`.
- **Traffic shape.** Real video: bursty, asymmetric-down, multi-flow.
  A tunnel: one long-lived bidirectional flow, steady symmetric
  throughput, hours-long sessions.
- **DNS correlation.** Subscribers who "stream" for hours without ever
  resolving the media domains.

**Mitigations**, ordered by effort:

1. Meter by **resolved destination / serving ASN** for zero-rated
   classes, not SNI alone.
2. **Enforce SNI/Host consistency** at CDN edges where feasible.
3. **Fingerprint client TLS stacks** on zero-rated flows; compare with
   the claimed application's expected fingerprint.
4. **Rate-shape or session-cap** zero-rated classes — bounds abuse
   without harming the sponsored-use case.
5. Standing SIEM rule: **volume-symmetric long-lived flows on media
   SNIs**.

## Operator control plane

The repository includes a working reference control plane for multi-lane
egress fabrics — not just docs:

<p align="center">
  <img src="control-plane/screenshots/zrtui-secured.svg" alt="zrtui terminal dashboard" width="820"/>
</p>

- **Realtime TUI** — mode, per-lane exit IP + geo, service states, killswitch posture, live traffic + connections; restart/shuffle/killswitch actions from the keyboard
- **Atomic mode switching** — flock-guarded transitions with rollback; never a half-state
- **Three-tier killswitch** — tunnel+LAN / strict lockdown / off, nft-based
- **Lane racing** — per-lane speed probes with hysteresis pinning

See [`control-plane/`](control-plane/README.md) for the feature map and
design notes.

## Related work

- Google and Amazon disabled classical domain fronting in **2018** —
  this work shows the primitive survives via Host-header routing
- sing-box / VLESS / WebSocket transport: [SagerNet/sing-box](https://github.com/SagerNet/sing-box)
- JA4+ network fingerprinting: [FoxIO-LLC/ja4](https://github.com/FoxIO-LLC/ja4)

## Citation

If this work informs your detection or metering design, a link back is
appreciated.
