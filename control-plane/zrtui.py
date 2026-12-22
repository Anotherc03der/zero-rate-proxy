#!/usr/bin/env python3
"""zrtui — realtime terminal dashboard for a lane-based egress stack.

Watches the moving parts an operator actually has to babysit:

  * mode state file      (transparent / rotating)
  * pool lanes           (local SOCKS listeners -> exit IP + geo + latency)
  * backing services     (systemd units behind the lanes)
  * killswitch           (nftables table presence)
  * tunnel API           (Clash-compatible: traffic + live connections)

Actions: watch pause/resume, restart selected lane/service, shuffle exit,
killswitch toggle, rescan. Every command and endpoint is env-overridable —
this is reference tooling, adapt it to your stack.

    pip install textual
    python3 zrtui.py

Env:
    MODE_FILE       state file holding "rotating"        (default /run/proxy-mode)
    LOCKMARK        lockdown marker path                 (default /run/proxy-lockdown)
    KSWITCH_TABLE   nft table name for the killswitch    (default proxycork)
    CLASH_API       Clash-compatible API base            (default http://127.0.0.1:9090)
    LANE_PORTS      "1185-1187" or "1185,1186"           (default 1185-1187)
    LANE_NETNS      comma list of netns names per lane   (default vpn1,vpn2,vpn3)
    UNITS           comma list of systemd units to watch (default below)
    SELECTOR        Clash selector name for pin/shuffle  (default exit)
    SUDO            sudo prefix                          (default "sudo -n")
    INTERVAL        watch refresh seconds                (default 5)
"""

import json
import os
import re
import shlex
import socket
import subprocess
import threading
import time
import urllib.request

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Footer, Label, Static

MODE_FILE = os.environ.get("MODE_FILE", "/run/proxy-mode")
LOCKMARK = os.environ.get("LOCKMARK", "/run/proxy-lockdown")
KSWITCH_TABLE = os.environ.get("KSWITCH_TABLE", "proxycork")
CLASH = os.environ.get("CLASH_API", "http://127.0.0.1:9090").rstrip("/")
SELECTOR = os.environ.get("SELECTOR", "exit")
SUDO = shlex.split(os.environ.get("SUDO", "sudo -n"))
INTERVAL = float(os.environ.get("INTERVAL", "5"))

UNITS = [u.strip() for u in os.environ.get(
    "UNITS", "sing-box.service,sing-box-rotating.service,dot-proxy.service").split(",") if u.strip()]


def _lane_ports():
    raw = os.environ.get("LANE_PORTS", "1185-1187")
    try:
        if "-" in raw:
            a, b = raw.split("-", 1)
            return list(range(int(a), int(b) + 1))
        return [int(x) for x in raw.replace(",", " ").split()]
    except ValueError:
        return [1185, 1186, 1187]


PORTS = _lane_ports()
LANE_NETNS = [n.strip() for n in os.environ.get(
    "LANE_NETNS", ",".join(f"vpn{i+1}" for i in range(len(PORTS)))).split(",")]
PORT2NS = dict(zip(PORTS, LANE_NETNS + [f"lane-{p}" for p in PORTS[len(LANE_NETNS):]]))

C_OK, C_BAD, C_WARN, C_DIM = "#22c55e", "#ef4444", "#f59e0b", "#8b90a8"


def get_mode():
    try:
        return "rotating" if open(MODE_FILE).read().strip() == "rotating" else "transparent"
    except Exception:
        return "transparent"


def port_open(p, host="127.0.0.1", timeout=0.6):
    try:
        s = socket.create_connection((host, p), timeout=timeout)
        s.close()
        return True
    except Exception:
        return False


IPRE = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$")


def _curl(url, timeout=6, socks_port=None, method="GET", data=None):
    cmd = ["curl", "-s", "--max-time", str(timeout)]
    if socks_port:
        cmd += ["--socks5-hostname", f"127.0.0.1:{socks_port}"]
    if data is not None:
        cmd += ["-X", method, "-H", "Content-Type: application/json", "-d", json.dumps(data)]
    try:
        r = subprocess.run(cmd + [url], capture_output=True, text=True, timeout=timeout + 2)
        return r.stdout.strip()
    except Exception:
        return ""


def exit_via(p):
    for url in ("https://api.ipify.org", "https://ifconfig.me"):
        out = _curl(url, 5, socks_port=p)
        if IPRE.match(out):
            return out
    return None


def host_exit():
    for url in ("https://api.ipify.org", "https://ifconfig.me"):
        out = _curl(url, 4)
        if IPRE.match(out):
            return out
    return None


def geo_of(ip):
    try:
        r = urllib.request.urlopen(f"http://ip-api.com/json/{ip}?fields=countryCode,country", timeout=4)
        d = json.loads(r.read())
        return d.get("countryCode", ""), d.get("country", "")
    except Exception:
        return "", ""


def flag_of(cc):
    if not cc or len(cc) != 2:
        return "🏳"
    return "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in cc.upper())


def selector_now():
    out = _curl(f"{CLASH}/proxies/{SELECTOR}", 2)
    try:
        return json.loads(out).get("now")
    except Exception:
        return None


def pin_exit(name):
    return bool(_curl(f"{CLASH}/proxies/{SELECTOR}", 3, method="PUT", data={"name": name}))


def unit_state(unit):
    try:
        r = subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True, timeout=3)
        return r.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def killswitch_on():
    try:
        return subprocess.run(
            SUDO + ["nft", "list", "table", "inet", KSWITCH_TABLE],
            capture_output=True, timeout=4).returncode == 0
    except Exception:
        return False


def clash_stats():
    """(up_Bps, down_Bps, [(host, chain, up, down), ...]) or None."""
    try:
        t = json.loads(urllib.request.urlopen(f"{CLASH}/traffic", timeout=3).read())
        c = json.loads(urllib.request.urlopen(f"{CLASH}/connections", timeout=3).read())
        rows = []
        for x in (c.get("connections") or [])[-12:]:
            md = x.get("metadata", {})
            rows.append((md.get("host") or md.get("destinationIP") or "?",
                         ">".join(x.get("chains") or []),
                         x.get("upload", 0), x.get("download", 0)))
        return t.get("up", 0), t.get("down", 0), rows
    except Exception:
        return None


def fmt_bps(b):
    if b > 1048576:
        return f"{b/1048576:.1f} MB/s"
    if b > 1024:
        return f"{b/1024:.1f} KB/s"
    return f"{b} B/s"


CSS = """
Screen { background: #16181f; color: #e8eaf2; }
#status { height: 3; padding: 0 2; border-bottom: solid #3a3d55; }
#mid { height: auto; max-height: 16; }
.panel { border: round #3a3d55; margin: 0 1; padding: 0 1; height: auto; }
.panel > .title { color: #8b90a8; text-style: bold; }
#lanes { width: 3fr; }
#services { width: 2fr; }
#conns { height: 1fr; min-height: 10; margin: 0 1; padding: 0 1; border: round #3a3d55; }
#traffic { height: 2; }
#logline { height: 2; padding: 0 2; color: #8b90a8; }
DataTable { background: transparent; }
"""


class ZrTui(App):
    TITLE = "zrtui — egress stack monitor"
    BINDINGS = [
        Binding("w", "toggle_watch", "watch"),
        Binding("r", "restart_sel", "restart"),
        Binding("s", "shuffle", "shuffle"),
        Binding("k", "killswitch", "killswitch"),
        Binding("R", "rescan", "rescan"),
        Binding("q", "quit", "quit"),
    ]
    CSS = CSS

    def __init__(self):
        super().__init__()
        self.state = {}          # last probe snapshot
        self.lane_rows = []      # port list mirrored into the table
        self.unit_rows = []
        self.watching = True
        self._probing = False
        self._lock = threading.Lock()

    def compose(self) -> ComposeResult:
        yield Static(id="status")
        with Horizontal(id="mid"):
            with Vertical(classes="panel", id="lanes"):
                yield Label("LANES — local SOCKS exits", classes="title")
                yield DataTable(id="lane-table")
            with Vertical(classes="panel", id="services"):
                yield Label("SERVICES", classes="title")
                yield DataTable(id="unit-table")
        with Vertical(id="conns"):
            yield Label("TRAFFIC + LAST CONNECTIONS", classes="title")
            yield Static(id="traffic")
            yield DataTable(id="conn-table")
        yield Static(id="logline")
        yield Footer()

    def on_mount(self):
        lt = self.query_one("#lane-table", DataTable)
        lt.add_columns("lane", "port", "status", "exit ip", "geo", "pinned")
        lt.cursor_type = "row"
        ut = self.query_one("#unit-table", DataTable)
        ut.add_columns("unit", "state")
        ut.cursor_type = "row"
        ct = self.query_one("#conn-table", DataTable)
        ct.add_columns("host", "outbound", "up", "down")
        self.refresh_now()
        self.timer = self.set_interval(INTERVAL, self.refresh_now)

    # ---------- probes (worker thread) ----------
    def refresh_now(self):
        if not self.watching or self._probing:
            return
        self._probing = True
        self.run_worker(self._probe, thread=True, exclusive=True, group="probe")

    def _probe(self):
        mode = get_mode()
        exit_ip = host_exit() or "—"
        cc, country = geo_of(exit_ip) if IPRE.match(exit_ip or "") else ("", "")
        lanes = {}
        threads = []
        def probe_lane(p):
            ip = exit_via(p) if port_open(p) else None
            lanes[p] = ip
        for p in PORTS:
            t = threading.Thread(target=probe_lane, args=(p,), daemon=True)
            t.start(); threads.append(t)
        for t in threads:
            t.join(timeout=9)
        lane_geo = {ip: geo_of(ip) for ip in lanes.values() if ip}
        units = {u: unit_state(u) for u in UNITS}
        ksw = killswitch_on()
        stats = clash_stats()
        pinned = selector_now() if mode == "rotating" else None
        snap = dict(mode=mode, exit_ip=exit_ip, exit_geo=(cc, country), lanes=lanes,
                    lane_geo=lane_geo, units=units, killswitch=ksw,
                    stats=stats, pinned=pinned, lockdown=os.path.exists(LOCKMARK),
                    at=time.strftime("%H:%M:%S"))
        self.call_from_thread(self._apply, snap)

    def _apply(self, s):
        self._probing = False
        self.state = s
        mode, exit_ip = s["mode"], s["exit_ip"]
        (cc, country) = s["exit_geo"]
        secured = mode == "rotating"
        mcol = C_OK if secured else C_BAD
        mname = "SECURED" if secured else "PLAIN SIGHT"
        ks = ("LOCKDOWN" if s["lockdown"] else ("killswitch armed" if s["killswitch"] else "KILLSWITCH OFF"))
        kcol = C_WARN if s["lockdown"] else (C_OK if s["killswitch"] else C_BAD)
        geo = f'{flag_of(cc)} {country}' if country else ""
        self.query_one("#status", Static).update(
            f'[{mcol}]● {mname}[/]  [{C_DIM}]exit[/] [b]{exit_ip}[/] {geo}'
            f'   [{kcol}]{ks}[/]   [{C_DIM}]as of {s["at"]}{"" if self.watching else " — PAUSED"}[/]')

        lt = self.query_one("#lane-table", DataTable)
        sel = lt.cursor_row if lt.row_count else None
        lt.clear()
        self.lane_rows = list(PORTS)
        for p in PORTS:
            ip = s["lanes"].get(p)
            ns = PORT2NS.get(p, f"lane-{p}")
            if ip:
                lcc, lc = s["lane_geo"].get(ip, ("", ""))
                pinned = s["pinned"] == ns
                lt.add_row(ns, str(p), f"[{C_OK}]live[/]", f"[b]{ip}[/]",
                           f"{flag_of(lcc)} {lc}", "[green]◉ pinned[/]" if pinned else "")
            else:
                lt.add_row(ns, str(p), f"[{C_BAD}]down[/]", "—", "", "")
        if sel is not None and lt.row_count:
            lt.move_cursor(row=min(sel, lt.row_count - 1))

        ut = self.query_one("#unit-table", DataTable)
        usel = ut.cursor_row if ut.row_count else None
        ut.clear()
        self.unit_rows = list(UNITS)
        for u in UNITS:
            st = s["units"].get(u, "unknown")
            col = C_OK if st == "active" else (C_BAD if st in ("failed", "inactive") else C_WARN)
            ut.add_row(u.removesuffix(".service"), f"[{col}]{st}[/]")
        if usel is not None and ut.row_count:
            ut.move_cursor(row=min(usel, ut.row_count - 1))

        stats = s["stats"]
        if stats:
            up, dn, rows = stats
            self.query_one("#traffic", Static).update(
                f'[{C_OK}]↑ {fmt_bps(up)}[/]   [{C_BAD}]↓ {fmt_bps(dn)}[/]   [{C_DIM}]{len(rows)} recent connections[/]')
            ct = self.query_one("#conn-table", DataTable)
            ct.clear()
            for host, chain, u, d in rows:
                ct.add_row(host[:38], chain[:26], fmt_bps(u), fmt_bps(d))
        else:
            self.query_one("#traffic", Static).update(f'[{C_DIM}]tunnel API unreachable at {CLASH}[/]')

    def note(self, msg):
        self.query_one("#logline", Static).update(f"[{C_DIM}]» {msg}[/]")

    # ---------- actions ----------
    def action_toggle_watch(self):
        self.watching = not self.watching
        self.note("watch resumed" if self.watching else "watch paused (w to resume)")
        if self.watching:
            self.refresh_now()

    def action_rescan(self):
        self._probing = False
        self.refresh_now()
        self.note("rescan requested")

    def _selected_row(self):
        lt = self.query_one("#lane-table", DataTable)
        ut = self.query_one("#unit-table", DataTable)
        if lt.has_focus and lt.row_count:
            return ("lane", lt.cursor_row)
        if ut.has_focus and ut.row_count:
            return ("unit", ut.cursor_row)
        return ("lane", lt.cursor_row) if lt.row_count else None

    def action_restart_sel(self):
        sel = self._selected_row()
        if not sel:
            self.note("nothing selected")
            return
        kind, idx = sel
        if kind == "lane":
            port = self.lane_rows[idx]
            ns = PORT2NS.get(port, f"lane-{port}")
            target, cmd = f"lane {ns}", SUDO + ["ip", "netns", "exec", ns, "systemctl", "restart", "sing-box"]
        else:
            unit = self.unit_rows[idx]
            target, cmd = f"unit {unit}", SUDO + ["systemctl", "restart", unit]
        self.note(f"restarting {target} …")
        def work():
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                msg = f"{target} restarted" if r.returncode == 0 else f"{target} restart failed: {r.stderr.strip()[:80] or 'sudo?'}"
            except Exception as e:
                msg = f"{target} restart error: {e}"
            self.call_from_thread(self.note, msg)
            time.sleep(1.5)
            self.call_from_thread(self.refresh_now)
        self.run_worker(work, thread=True, group="action")

    def action_shuffle(self):
        if self.state.get("mode") != "rotating":
            self.note("shuffle only applies in SECURED mode")
            return
        choices = [PORT2NS.get(p, f"lane-{p}") for p in PORTS
                   if self.state.get("lanes", {}).get(p) and PORT2NS.get(p, f"lane-{p}") != self.state.get("pinned")]
        if not choices:
            self.note("no alternate live lane")
            return
        import random
        pick = random.choice(choices)
        self.note(f"shuffle -> {pick}")
        def work():
            ok = pin_exit(pick)
            self.call_from_thread(self.note, f"shuffle {'ok' if ok else 'failed'}: {pick}")
            time.sleep(1.2)
            self.call_from_thread(self.refresh_now)
        self.run_worker(work, thread=True, group="action")

    def action_killswitch(self):
        self.note("toggling killswitch …")
        def work():
            try:
                on = killswitch_on()
                arg = "off" if on else "on"
                r = subprocess.run(SUDO + ["/usr/local/bin/proxy-cork", arg],
                                   capture_output=True, text=True, timeout=15)
                msg = "killswitch disarmed" if (on and r.returncode == 0) else \
                      ("killswitch armed" if r.returncode == 0 else f"cork failed: {r.stderr.strip()[:80]}")
            except Exception as e:
                msg = f"killswitch error: {e}"
            self.call_from_thread(self.note, msg)
            time.sleep(1.0)
            self.call_from_thread(self.refresh_now)
        self.run_worker(work, thread=True, group="action")


if __name__ == "__main__":
    ZrTui().run()
