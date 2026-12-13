#!/bin/bash
# Generate vless:// share links + QR codes for each SNI front
# Usage: ./gen-qr.sh [pngdir]
set -e
UUID="52cc2591-bead-4b22-93dc-447f852b575c"
RELAY_HOST="ws-relay-661708341500.us-central1.run.app"
OUT="${1:-./qrs}"
mkdir -p "$OUT"

gen() {
    local name="$1" sni="$2" port="${3:-443}"
    # vless://uuid@host:port?params#name  -- host = SNI front, Host header = relay
    local link="vless://${UUID}@${sni}:${port}?encryption=none&security=tls&sni=${sni}&alpn=http%2F1.1&allowInsecure=1&type=ws&path=%2Fws&host=${RELAY_HOST}#zero-rate-${name}"
    echo "$link" > "$OUT/${name}.txt"
    qrencode -o "$OUT/${name}.png" -s 8 "$link"
    echo "$name -> $link"
    qrencode -t ANSIUTF8 "$link"
}

gen youtube www.youtube.com
gen mobile-youtube m.youtube.com
gen snapchat snapchat.com
echo "QRs written to $OUT/"
