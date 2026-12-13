# Contributing

Keep configs valid: run `sing-box check` on every changed JSON before
committing. `ci` runs the same checks plus shellcheck. Do not commit live
certs, logs, or QR output; `gen-qr.sh` output goes to `qrs/` which is
ignored.
