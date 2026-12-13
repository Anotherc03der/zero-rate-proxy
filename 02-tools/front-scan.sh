#!/bin/bash
# Probe candidate domains for Host-header fronting through the GCP edge.
# For each domain, opens TLS to the edge with SNI=<domain> but Host=<relay>;
# if the relay answers (400 on a plain GET to /ws), the domain still fronts.
# Billing status cannot be tested from here: check the carrier account after.
# Usage: front-scan.sh domains.txt
set -u
RELAY_HOST="ws-relay-ejcq2wwy3a-uc.a.run.app"
LIST="${1:?usage: front-scan.sh domains.txt}"

while read -r domain; do
    [ -z "$domain" ] && continue
    code=$(curl -sk -o /dev/null -w '%{http_code}' -m 8 \
        --resolve "$domain:443:$(dig +short "$RELAY_HOST" | head -1)" \
        -H "Host: $RELAY_HOST" "https://$domain/ws" 2>/dev/null)
    case "$code" in
        400|426|101) echo "FRONTS   $domain  (relay answered $code)";;
        503|502)     echo "routes   $domain  (reached ws-relay, service down $code)";;
        *)           echo "dead     $domain  (got $code)";;
    esac
done < "$LIST"
