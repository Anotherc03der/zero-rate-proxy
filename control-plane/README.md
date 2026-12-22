# control-plane — reference operator tooling for the egress stack

<p align="center">
  <img src="screenshots/zrtui-secured.svg" alt="zrtui — SECURED state: lane pool, services, traffic, killswitch" width="880"/>
</p>

Terminal tooling for operating a lane-based egress fabric — the layer
that answers the questions operators actually need answered: *which
exit am I on, is anything leaking, what happens when a lane dies.*

Nothing here is carrier- or metering-specific: it manages any
lane-based egress (VPN provider pools, WireGuard fleets, proxy groups)
exposed as local SOCKS listeners behind a Clash-compatible API.

## Components

| File | What it is |
|---|---|
| `zrtui.py` | **Realtime TUI dashboard** — mode state, per-lane exit IP + geo + live/dead, backing-service states, killswitch posture, Clash-API traffic + connection table. Actions: watch pause/resume, restart selected lane/service, shuffle exit, killswitch toggle, rescan |
| `proxy-toggle` | Atomic mode switch — `flock`-guarded, half-state recovery, parallel provider teardown + tunnel startup, readiness probing, full rollback on failure. Provider commands env-overridable (`VPN_CONNECT`/`VPN_DISCONNECT`, `ROTATING_SVC`) |
| `proxy-cork` | nftables killswitch — three postures: `on` (tunnel+LAN+DNS bootstrap), `lockdown` (tunnel only, persisted via marker), `off` |
| `speedracer.py` | Lane speed-racing daemon — probes each lane against a fixed-size object, pins the Clash selector to the fastest with hysteresis (`1.30`) to prevent flapping |

## zrtui — the dashboard

`zrtui.py` is a [textual](https://textual.textualize.io/) TUI that keeps
the whole stack on one screen:

- **Status line** — `SECURED` / `PLAIN SIGHT`, exit IP + geo, killswitch
  posture, last-refresh clock
- **LANES** — every local SOCKS lane: live/down, exit IP, geolocation,
  which lane currently holds the pin
- **SERVICES** — `systemctl is-active` for each backing unit
- **TRAFFIC + LAST CONNECTIONS** — live throughput and the connection
  table straight from the tunnel's Clash API
- **Keys** — `w` pause/resume watch · `r` restart the selected lane or
  service · `s` shuffle to a random live lane · `k` toggle the
  killswitch · `R` rescan now · `q` quit

Everything external is env-overridable — see the module docstring for
`MODE_FILE`, `LANE_PORTS`, `LANE_NETNS`, `UNITS`, `CLASH_API`,
`KSWITCH_TABLE`, `SELECTOR`, `SUDO`, `INTERVAL`.

```
pip install textual
python3 zrtui.py
```

The plain-sight view (direct mode — the state the dashboard exists to
warn you about):

<p align="center">
  <img src="screenshots/zrtui-plain.svg" alt="zrtui — PLAIN SIGHT state" width="880"/>
</p>

## Design notes — the parts worth stealing

- **Atomic switching is the hard part.** The toggle either completes a
  full transition or rolls back — a half-state (tunnel up but selector
  pointing nowhere, or provider torn down with no replacement) is the
  primary source of "I thought I was protected" leaks.
- **Three containment tiers, not two.** `cork on` permits LAN + DNS
  bootstrap (usable LAN while tunneled); `lockdown` cuts LAN too —
  useful when the LAN itself is adversarial. The distinction matters:
  most killswitches are all-or-nothing, which pushes operators to
  disable them when they need local resources.
- **Hysteresis in the racer.** Pinning to "current fastest" without
  hysteresis oscillates between lanes under noise; requiring a 30%
  margin before switching stabilizes routing at the cost of being a
  beat behind real optimum — the correct trade.
- **Probes off the UI thread.** The dashboard never blocks rendering on
  a probe: lane checks run parallel on a worker, the screen repaints
  when results land. A monitoring tool that freezes is a monitoring
  tool that gets disabled.

## Assumed environment

- Tunnel daemon exposing a Clash-compatible API at `127.0.0.1:9090`
  (sing-box `clash_api` or mihomo)
- Lanes as local SOCKS listeners `127.0.0.1:LANE_PORTS`
- `sudo -n` access to `proxy-toggle`/`proxy-cork`/service restarts
  (install them to `/usr/local/bin`, whitelist in sudoers)
- `zrtui.py` needs Python 3.10+ and `pip install textual`
