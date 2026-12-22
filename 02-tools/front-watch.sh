#!/bin/bash
# Watch each SNI front and fail the selector over when one dies.
# Uses the running client's Clash API to latency-test every front and
# switches sni-selector to the first one that still answers.
# Usage: front-watch.sh [interval_seconds]   (default 60)
set -u
API="${CLASH_API:-http://127.0.0.1:9090}"
SELECTOR="${SELECTOR:-sni-selector}"
INTERVAL="${1:-60}"
TEST_URL="https://www.gstatic.com/generate_204"
TIMEOUT=3000

probe() {  # $1 = outbound tag -> latency ms or empty
    curl -sf -m $((TIMEOUT/1000 + 2)) \
      "$API/proxies/$1/delay?timeout=$TIMEOUT&url=$TEST_URL" \
      | grep -oP '"delay":\s*\K[0-9]+'
}

while true; do
    current=$(curl -sf -m 5 "$API/proxies/$SELECTOR" | grep -oP '"now":\s*"\K[^"]+')
    alive=""
    for tag in $(curl -sf -m 5 "$API/proxies/$SELECTOR" | grep -oP '"all":\s*\[[^]]*\]' | grep -oP '"[^"]+"' | tr -d '"' | grep -v '^\['); do
        if probe "$tag" >/dev/null; then alive="$tag"; break; fi
    done
    if [ -z "$alive" ]; then
        echo "$(date -u +%FT%TZ) all fronts dead" >&2
    elif [ "$alive" != "$current" ]; then
        curl -sf -m 5 -X PUT "$API/proxies/$SELECTOR" -d "{\"name\":\"$alive\"}" >/dev/null \
          && echo "$(date -u +%FT%TZ) switched $current -> $alive"
    fi
    sleep "$INTERVAL"
done
