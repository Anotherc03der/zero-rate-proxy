# Technical analysis — SNI-based zero-rating classification

## 1. The trust boundary that doesn't exist

Zero-rating ("sponsored data") requires the carrier to classify a flow
as belonging to a sponsored service *before* it can bill differently.
The cheapest classification point is the TLS ClientHello `SNI` — it is
plaintext, arrives in the first packet, and requires no state.

The problem: **SNI is a client claim, not a verified property.** Its
purpose is name-based virtual hosting — telling the *server* which
certificate to present. Nothing in RFC 6066 or its successors binds SNI
to the eventual destination, the application, or the payload.

A metering pipeline that reads SNI is reading a string the subscriber
typed.

## 2. The second plane: edge routing

CDN edges evolved to solve a different problem: TLS termination at scale
for thousands of tenants. Google's frontend terminates `*.run.app`,
`youtube.com`, and hundreds of other properties on shared anycast IPs.
After termination it must still route — and the routing key it uses is
the HTTP `Host` header, not the SNI.

| Plane | Reads | Trusts |
|---|---|---|
| Carrier meter | `SNI` (TLS handshake) | claims it's youtube.com |
| CDN edge router | `Host` (HTTP request) | routes to run.app service |

Neither plane validates the other. The composite attack is a flow that
is *simultaneously honest to both readers*: SNI really is youtube.com,
Host really is the relay — and the traffic is a VLESS tunnel.

## 3. Why "domain fronting is dead" was premature

Google's 2018 deprecation broke *classical* fronting — a mismatched
SNI/Host where the SNI domain is *also* served by the same frontend.
Google's fix enforced that SNI and Host must be "related." But
multi-tenant services like Cloud Run create a residual gap: `run.app`
services are reached by Host-header routing across the shared edge, and
the relation check operates per-service-account, not per-tenant. The
primitive survived — it moved from cross-domain to cross-tenant.

## 4. The metering failure modes

Not all zero-rating implementations are equally weak:

| Meter design | Resistance |
|---|---|
| SNI substring match | fully bypassed |
| SNI + dest-IP allowlist | bypassed if the allowlist covers the shared edge (it must — same IPs serve real youtube.com) |
| SNI + DPI application fingerprint | holds — costly to run at scale |
| Dest ASN / serving-infra match | holds — the relay is visible as non-video infra |
| Session accounting vs. claimed service telemetry | holds — but few carriers correlate |

The cheapest complete fix is destination-based metering for the
zero-rated class — which is why the detection artifacts prioritize
ASN/infra mismatch and DNS correlation over SNI parsing.

## 4.5 Beyond SNI: the full evasion stack

SNI is only the billing-plane entry. A production evasion build layers
TLS fingerprint mimicry (uTLS), TTL normalization, MSS clamping, IPv6
suppression, connectivity-probe satisfaction, leak containment, and
transport isolation on top — each defeating a different carrier
detection primitive, and each leaving its own residual fingerprint.
The complete mechanism↔countermeasure catalog lives in
[EVASION-MECHANISMS.md](EVASION-MECHANISMS.md).

## 5. Defensive model

Detection is a **conjunction problem**: no single field is a signature,
but the tunnel cannot simultaneously fake (a) SNI, (b) destination
infra, (c) client TLS fingerprint, (d) traffic shape, and (e) DNS
history — because faking each one breaks a different requirement of the
relay. Fix any one plane to validate another and the primitive dies.

## References

- Domain fronting deprecation: Google & Amazon, April 2018
- sing-box / VLESS transport: https://github.com/SagerNet/sing-box
- JA4+ fingerprinting: https://github.com/FoxIO-LLC/ja4
