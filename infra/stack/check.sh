#!/bin/sh
# The front door from outside: the core's health answers, every other route is refused.
# Quiet when all goes well. The address defaults to the stack's own, 127.0.0.1:8080.
set -eu
door=${1:-http://127.0.0.1:8080}
health=$(curl -fs --retry 30 --retry-all-errors --retry-delay 1 "$door/core/health") ||
  { echo "the core's health did not answer through the front door"; exit 1; }
[ "$health" = '{"status":"ok"}' ] || { echo "health answered $health"; exit 1; }
# A POST to the health path is refused by the front door; the core itself would answer 405.
for request in "GET /core/nothing" "POST /core/health" "GET /api/health" "GET /"; do
  code=$(curl -s -o /dev/null -w '%{http_code}' -X "${request% *}" "$door${request#* }")
  [ "$code" = 404 ] || { echo "$request answered $code, not 404"; exit 1; }
done
