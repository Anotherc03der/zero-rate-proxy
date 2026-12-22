# Expected outputs

Reference samples of what a firing detection looks like — useful for
pipeline testing before deploying the artifacts.

## Zeek — `zerorate_tunnel.zeek` notice

```json
{"ts":1735000000.123456,"note":"ZeroRate::ZeroRate_Tunnel_Suspect",
 "msg":"sustained symmetric TLS on zero-rated SNI www.youtube.com (dur=47m up=81234567 dn=77123456 sym=0.95)",
 "src":"10.0.0.44","actions":["Notice::ACTION_LOG"]}
```

## Suricata EVE — sid 9000001 (WS upgrade on media SNI)

```json
{"timestamp":"2026-12-22T01:30:00.000Z","event_type":"alert",
 "src_ip":"10.0.0.44","dest_port":443,
 "alert":{"signature":"ZERORATE WS upgrade on zero-rated media SNI","sid":9000001},
 "tls":{"sni":"www.youtube.com"},"http":{"hostname":"relay.run.app"}}
```

## What a real video session looks like (for FP tuning)

- Flow count: 8–30 concurrent TLS connections per app session
- Duration: seconds–minutes per flow, not hours
- Symmetry: <0.1 (download-dominant)
- DNS: resolver hits for `googlevideo.com`, `youtubei.googleapis.com`
  present before/during flows
