# Fronts

A front is anything that terminates the client's TLS, reads the HTTP `Host`
header, and forwards the WS upgrade to the relay. The client config only
needs three fields per front: `server`, `tls.server_name`,
`transport.headers.Host`.

| Front | Adapter | Notes |
|---|---|---|
| GCP edge | built in | Cloud Run routes on `Host`; SNI can be any domain the carrier zero-rates |
| Cloudflare Workers | `cloudflare-worker.js` | Re-originates the upgrade to `RELAY`; attach a custom zero-rated domain for SNI |
| Azure Front Door | none needed | Route rule: match `/*` on the fronted endpoint, forward to the run.app origin, preserve `Host` |
| Fastly | none needed | VCL: set `req.http.Host` to the run.app hostname, backend = run.app:443 |

The relay never changes. Only the client profile and the SNI front move.
