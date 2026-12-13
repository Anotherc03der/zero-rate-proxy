#!/bin/bash
set -e
BASE=/home/deck/zero-rate-proxy/01-client-singbox/config-linux-patched.json
OUTDIR="${OUTDIR:-/home/deck/vpn-pool/conf}"
mkdir -p "$OUTDIR"
python3 - "$BASE" "$OUTDIR" <<'PY'
import json,sys
base=json.load(open(sys.argv[1])); out=sys.argv[2]
fronts=["vless-yt","vless-mobile","vless-snap"]
for i in (1,2,3):
    c=json.loads(json.dumps(base))
    c["inbounds"]=[{"type":"mixed","tag":"mixed-in","listen":"10.200.%d.2"%i,"listen_port":1080}]
    c["experimental"]={"clash_api":{"external_controller":"10.200.%d.2:9090"%i}}
    for s in c.get("dns",{}).get("servers",[]):
        s.pop("detour",None)
    for r in c.get("dns",{}).get("rules",[]):
        r.pop("detour",None)
    for ob in c["outbounds"]:
        if ob.get("type")=="selector":
            ob["outbounds"]=[fronts[i-1]]; ob["default"]=fronts[i-1]
        ob.pop("bind_interface",None)
        ob.pop("domain_resolver",None)
    c.setdefault("route",{})["default_domain_resolver"]={"server":"cloudflare-doh","strategy":"ipv4_only"}
    json.dump(c,open("%s/vpn%d.json"%(out,i),"w"),indent=2,ensure_ascii=False)
    print("wrote %s/vpn%d.json front=%s"%(out,i,fronts[i-1]))
PY
