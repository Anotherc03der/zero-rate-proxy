# Security

This repo carries live credentials in configs (VLESS UUID, relay hostname).
Keep the repository private. Rotate the UUID in both `server.json` and
`config-linux-patched.json` together if it ever leaks; clients authenticate
only by UUID.

Report issues privately by opening a GitHub issue titled `[security]`
with no secrets in the body, or contact the owner directly.
