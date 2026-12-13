<div align="center">

# zero-rate-proxy

Carrier zero-rating bypass: spoofed SNI on the wire, `Host`-routed through
GCP edge, VLESS over WebSocket underneath.

[![ci](https://github.com/Anotherc03der/zero-rate-proxy/actions/workflows/ci.yml/badge.svg)](https://github.com/Anotherc03der/zero-rate-proxy/actions/workflows/ci.yml)
![sing-box](https://img.shields.io/badge/sing--box-1.12%2B-1f6feb)
![linux](https://img.shields.io/badge/linux-client-333?logo=linux&logoColor=white)
![cloud run](https://img.shields.io/badge/relay-cloud%20run-4285F4?logo=googlecloud&logoColor=white)
![license](https://img.shields.io/badge/license-MIT-3a3)

</div>

## How it works

```mermaid
flowchart LR
    subgraph clients[on-device]
        L["laptop<br/>sing-box tun0 + socks 127.0.0.1:1080"]
        P["phone<br/>vless:// profile from QR"]
    end

    subgraph carrier[carrier meter]
        F1["zero-rated<br/>youtube.com"]
        F2["zero-rated<br/>snapchat.com"]
        F3["zero-rated<br/>m.youtube.com"]
    end

    subgraph gcp[GCP]
        E["google edge<br/>routes on Host header"]
        R["ws-relay<br/>Cloud Run :8080"]
    end

    L -->|"TLS SNI = youtube.com"| F1
    L -->|"TLS SNI = snapchat.com"| F2
    P -->|"TLS SNI = m.youtube.com"| F3
    F1 & F2 & F3 -->|"WS Host: ws-relay-...run.app"| E
    E --> R
    R -->|"VLESS"| D(("destination"))
```

The carrier meters `youtube.com` and `snapchat.com` at zero, so the TLS
handshake bills nothing. GCP edge ignores SNI for routing and reads the HTTP
`Host` header, which points at the Cloud Run relay. The relay terminates TLS
and speaks VLESS to the real destination.

## Layout

| Path | What it is |
|---|---|
| `00-server-relay/` | Relay container: nginx edge (camouflage site + `/ws` and `/up` upgrades), sing-box VLESS server, `fronts/` adapters for Cloudflare Workers and other CDNs, `deploy.sh` |
| `01-client-singbox/` | Linux client: TUN + mixed SOCKS on `127.0.0.1:1080`, Saudi split-routing rules, geoip |
| `02-tools/` | `gen-qr.sh` makes vless:// links and QR PNGs (ws + httpupgrade profiles), `front-watch.sh` fails the selector over when a front dies, `front-scan.sh` probes candidate domains for Host-header routing, `monitor/` is a live traffic page served by the Clash API |
| `03-vpn-pool/` | Netns pool: three sing-box instances, one per SNI front, SOCKS exits on `127.0.0.1:1185-1187` |
| `04-sys/` | Reference copies of the system pieces: systemd unit, sysctl tuning, `killswitch.nft` egress lockdown, Wi-Fi hotspot, DoT shim |

## Client

Requires sing-box 1.12+. The client opens `tun0` and a mixed SOCKS/HTTP
listener. Saudi TLDs and banking/gov domains route direct; everything else
tunnels. IPv6 is blocked outright.

```bash
sudo systemctl enable --now sing-box
curl --socks5 127.0.0.1:1080 https://api.ipify.org
```

Monitor page: `http://127.0.0.1:9090/ui` while the client runs.

## Phone clients

Any phone app that speaks VLESS over WebSocket can join the tunnel. The
share link carries the front domain as SNI, the relay hostname as the WS
Host header, and `allowInsecure` since the relay cert is self-signed.

Run the generator once on the laptop:

```bash
./02-tools/gen-qr.sh
```

It writes one PNG and one `vless://` text link per SNI front into `./qrs`
(`youtube`, `mobile-youtube`, `snapchat`). Each front is a separate profile,
so if one domain stops being zero-rated, scan the next.

To connect a phone:

1. Install a client app. `v2rayNG` on Android is the most reliable; `NekoBox` and `Hiddify` also work. On iOS use `Streisand` or `FoXray`.
2. Open the app, choose import from QR code, and scan the PNG from `./qrs`. Alternatively paste the matching `.txt` link if the app has no camera import.
3. Enable the new profile and connect. Phone traffic now leaves through the SNI front to the Cloud Run relay; to the carrier it looks like plain TLS to the front domain.

The phone does not need the laptop. The QR profile talks to the relay
directly, which also makes it the fallback when the laptop tunnel is down.

## Server

```bash
cd 00-server-relay
./deploy.sh          # gcloud run deploy ws-relay --source .
```

The GCP edge terminates TLS; the container speaks plain HTTP. nginx owns
`:8080`, serves a bland status page to anything that is not an upgrade,
and proxies `/ws` and `/up` to the sing-box VLESS inbounds on `8081` and
`8082`. Probers get a generic site, not a dead port.

## Pool

```bash
sudo systemctl start vpn-pool    # three exits, one per SNI front
```

| Exit | Front |
|---|---|
| `socks5://127.0.0.1:1185` | youtube |
| `socks5://127.0.0.1:1186` | m.youtube.com |
| `socks5://127.0.0.1:1187` | snapchat.com |

## Swapping the front

Works while the carrier zero-rates the SNI and the CDN routes by `Host`.
If Google kills Host-header routing, move the front to Cloudflare Workers
or Azure Front Door. Only three fields change in the client config:
`server`, `tls.server_name`, `transport.headers.Host`.

Greetz fly out to Abu Zahrah :D
