#!/usr/bin/env python3
# Lane throughput racer: measures real download speed per lane, pins selector to fastest.
import subprocess, time, json, os

PORTS = [int(p) for p in os.environ.get("LANE_PORTS","20001-20010").replace("-"," ").split()] if "-" not in os.environ.get("LANE_PORTS","") else list(range(int(os.environ["LANE_PORTS"].split("-")[0]), int(os.environ["LANE_PORTS"].split("-")[1])+1))
CLASH = "http://127.0.0.1:9090"
TAGS = {}
INTERVAL = 150
PROBE_BYTES = 104857600  # oversized; window-limited instead
HYSTERESIS = 1.30
LOG = os.environ.get("RACER_LOG", "/var/log/lane-speedracer.log")

def log(msg):
    try:
        with open(LOG, "a") as f:
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except Exception:
        pass

def build_tags():
    global TAGS
    try:
        r = subprocess.run(["sudo","cat", os.environ.get("ROTATING_CONF","/etc/sing-box/rotating-proxy.json")], capture_output=True, text=True, timeout=5)
        c = json.loads(r.stdout)
        for ob in c.get("outbounds", []):
            if ob.get("type") == "socks":
                TAGS[int(ob["server_port"])] = ob["tag"]
    except Exception as e:
        log(f"config read fail: {e}")

def speed_test(port):
    try:
        r = subprocess.run(["curl","-s","--max-time","4.5","-o","/dev/null","-w","%{speed_download}",
                            "--socks5-hostname", f"127.0.0.1:{port}",
                            f"https://speed.cloudflare.com/__down?bytes={PROBE_BYTES}"],
                           capture_output=True, text=True, timeout=7)
        return float(r.stdout.strip() or 0)
    except Exception:
        return 0.0

def api(path, method="GET", data=None):
    cmd = ["curl","-s","--max-time","2","-X",method]
    if data: cmd += ["-d", data]
    cmd.append(CLASH + path)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=4)
        return r.stdout
    except Exception:
        return ""

def current_member():
    try:
        return json.loads(api("/proxies/exit")).get("now", "rotating")
    except Exception:
        return "rotating"

def race():
    results = {}
    for port in PORTS:
        tag = TAGS.get(port)
        if not tag: continue
        sp = speed_test(port)
        if sp > 50000:
            results[tag] = sp
    if not results:
        log("race: no live lanes")
        return
    cur = current_member()
    cur_speed = results.get(cur, 0)
    best = max(results, key=results.get)
    best_speed = results[best]
    mb = lambda b: f"{b/1048576:.1f}"
    log("race: " + " ".join(f"{t}={mb(s)}" for t,s in sorted(results.items(), key=lambda x:-x[1])[:5]))
    if cur != best and best_speed > max(cur_speed, 1) * HYSTERESIS:
        api("/proxies/exit", "PUT", json.dumps({"name": best}))
        log(f"PIN {cur}({mb(cur_speed)}) -> {best}({mb(best_speed)})")

def main():
    build_tags()
    log(f"speedracer start, {len(TAGS)} lanes mapped")
    while True:
        try:
            mode = open("/run/proxy-mode").read().strip()
        except Exception:
            mode = "transparent"
        if mode == "rotating":
            try:
                race()
            except Exception as e:
                log(f"race error: {e}")
        time.sleep(INTERVAL)

if __name__ == "__main__":
    main()
