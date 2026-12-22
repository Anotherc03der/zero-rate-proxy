# Changelog

All notable changes follow [semver](https://semver.org).

## [2.2.1] — 2026-12-23

### Changed
- `control-plane/` now ships `zrtui.py` — a realtime textual TUI for the
  egress stack (lane pool, services, traffic, killswitch, restart and
  shuffle actions) replacing the previous GUI-centric tooling; all
  external commands and endpoints are env-overridable
- `proxy-toggle` provider commands are generic env-overrides with no
  vendor defaults; all lane port ranges and internal names are generic
- Server relay wired end-to-end: nginx fronts :8080 with the decoy
  site, sing-box serves VLESS-WS on :8081 and VLESS-HTTPUpgrade on
  :8082, and the Dockerfile actually installs and runs both

### Fixed
- `03-vpn-pool/down.sh` deleted DNAT rules on a different port range
  than `up.sh` created them — teardown now removes what it adds
- Sigma rule IDs are now spec-valid UUIDv4s; `validate.py` exempts the
  `id:` declaration from the no-secret UUID invariant so both hold
- Sigma reference links point at `/blob/main/` paths (were 404s)
- `dot-proxy` defaults resolve env vars correctly instead of carrying
  literal shell syntax into Python strings
- `killswitch.nft` documents the empty-`relay4` fail-closed posture

## [2.2.0] — 2026-12-22

### Added
- Original reference implementation restored (sanitized): `02-tools/`
  front-scan / front-watch / gen-qr, `03-vpn-pool/` per-front netns
  SOCKS pool, `04-sys/` host layer (virtual-AP hotspot with TTL/MSS/
  IPv6/probe evasion, DoT captive-portal answerer, nft + iptables
  killswitches, BBR sysctl, systemd unit), relay-side nginx config,
  entrypoint, decoy status site, and edge-front adapters incl. a
  Cloudflare Workers re-originator
- `control-plane/` README feature map + `zrtui` dashboard screenshots

## [2.1.0] — 2026-12-22

### Added
- `control-plane/` — reference operator control plane: `zrtui`
  realtime terminal dashboard (mode state, per-lane exit geo, service
  states, traffic + connections, restart/shuffle/killswitch actions),
  atomic `proxy-toggle` mode switcher, three-tier `proxy-cork` nft
  killswitch, `speedracer.py` lane-racing daemon

## [2.0.0] — 2026-12-22

### Added
- `docs/EVASION-MECHANISMS.md` — the complete catalog: eight evasion
  mechanism families (SNI, uTLS fingerprint, TTL mangle, MSS clamp,
  IPv6 suppression, probe satisfaction, killswitch, netns isolation)
  mapped against their residual fingerprints
- `detection/ttl_anomaly.zeek` — per-subscriber TTL-uniformity detector
- `detection/p0f-notes.md` — passive-OS-fingerprint methodology: the
  TCP-options × TTL split that survives header mangling
- Sigma rules `zerorate_ttl_uniform` and `zerorate_stack_split`
- SIEM queries for TTL variance, stack/TTL mismatch, IPv6 silence

### Changed
- Reframed project scope: from SNI-classification weakness to the full
  carrier-edge trust boundary

## [1.1.0] — 2026-12-22

### Added
- `detection/`: Suricata ruleset (5 rules), Zeek tunnel-shape detector,
  SIEM query compendium (KQL / SPL / carrier-DPI aggregations)
- Research-grade packaging: `CITATION.cff`, `SECURITY.md`, detection
  documentation with false-positive analysis
- `docs/ANALYSIS.md` — full technical writeup

### Changed
- README rewritten as research writeup: thesis, architecture, detection
  & mitigation guidance for operators

### Removed
- Operational tooling (QR onboarding, hotspot scripts, tunnel pool,
  systemd units) — outside the research scope
- Binary blobs; sing-box is referenced upstream, `geoip.db` is
  user-supplied (MaxMind licensing)

## [1.0.0] — 2026-12-22

Initial public release: reference relay + client, SNI-classification
analysis.
