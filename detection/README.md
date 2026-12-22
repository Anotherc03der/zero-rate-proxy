# Detection artifacts

Deployable logic for catching SNI-based zero-rating abuse. Each family
targets a different stage of the kill chain; they compose — any single
signal is tunable, the conjunction is near-signature.

## Artifact table

| Artifact | Type | Signal family | FP risk | Deploy effort |
|---|---|---|---|---|
| `sigma/` | Sigma rules (portable to any backend via pySigma) | Host/SNI divergence, WS-on-media, tunnel shape, TTL mangle, stack split | low–med | drop into pipeline |
| `suricata.rules` | Suricata IDS | WS upgrade, Host divergence, volume threshold | low | copy into ruleset |
| `zerorate_tunnel.zeek` | Zeek script | flow symmetry + duration on media SNIs | med | `@load` in local.zeek |
| `ttl_anomaly.zeek` | Zeek script | per-subscriber TTL uniformity (mangle signature) | low–med | needs TTL-exposing conn feed |
| `p0f-notes.md` | methodology | TCP-options × TTL split (the fingerprint that survives mangling) | low | p0f on uplink + correlation |
| `siem-queries.md` | KQL / SPL / DPI aggregations | all of the above + DNS correlation | varies | adapt field names |
| `examples/` | expected outputs | — | — | reference |

## Signal summary

| # | Signal | Where it lives | Why it works |
|---|---|---|---|
| 1 | SNI claims media, Host claims edge | edge/proxy logs | meter and router read different fields |
| 2 | WS upgrade on media SNI | proxy/TLS inspection | video is H2/H3, never HTTP/1.1 WS |
| 3 | TLS fingerprint ≠ claimed app | JA4/JA4+ tooling | sing-box ClientHello ≠ Chrome/YouTube app |
| 4 | Long symmetric single flow | conn/netflow/Zeek | video is bursty, asymmetric, multi-flow |
| 5 | No DNS for "used" domains | resolver/DPI | tunneled SNI is claimed, never resolved |
| 6 | Dest ASN ≠ serving infra | flow export | youtube SNI must land on Google Video, not GCP Cloud Run |
| 7 | Zero TTL variance per subscriber | flow export w/ TTL | `TTL --ttl-set` manufactures uniformity where variance is natural |
| 8 | TTL says iOS, TCP options say Linux | p0f / passive fingerprint | TTL is one iptables field; option ordering is kernel behavior |
| 9 | IPv6 silence on dual-stack | DPI / resolver | iOS always attempts HEv2; a stack that never tries was amputated |
| 10 | ALPN h1 on h2/h3-native SNI | TLS handshake | WS transport forces http/1.1 where real clients negotiate h2/h3 |

## False-positive philosophy

Rules are tagged `experimental` and default to **alert-don't-block**.
The DNS-correlation signal (#5) has the lowest FP rate and is the
recommended first deployment. Upload-direction analysis (`orig` volume
dominance) separates tunnel abuse from legitimate live-stream
publishing — the highest-FP scenario.

Report false positives via the
[false-positive issue template](../.github/ISSUE_TEMPLATE/false_positive.md);
confirmed FPs get a `falsepositives:` field entry and a changelog note.

## Conversion

Sigma rules convert to any backend:

```bash
pip install pysigma-backend-elasticsearch pysigma-backend-splunk
sigma convert -t lucene detection/sigma/*.yml
sigma convert -t splunk detection/sigma/*.yml
```
