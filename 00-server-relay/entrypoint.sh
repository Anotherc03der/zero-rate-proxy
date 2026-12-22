#!/bin/sh
set -e
sing-box run -c /app/server.json &
exec nginx -c /app/nginx.conf -g "daemon off;"
