#!/usr/bin/env bash
# Proves the NetworkPolicy: a non-M5 pod cannot reach the internet, an M5 pod can.
# Keep the output as the "NetworkPolicy test" screenshot.
set -u
NS=${NS:-idea-validator}
URL=${URL:-https://api.github.com/zen}
IMG=curlimages/curl:8.10.1

run() {  # $1=pod name, $2=app label
  kubectl run "$1" -n "$NS" --rm -i --restart=Never --image="$IMG" --labels "app=$2" \
    --command -- curl -sS -m 8 -o /dev/null -w "%{http_code}" "$URL" 2>&1
}

echo "== 1. pod WITHOUT the tools label (must FAIL) =="
out=$(run np-denied probe); rc=$?
echo "$out"; [ $rc -ne 0 ] && denied=ok || denied=bad

echo "== 2. pod WITH label app=tools (must SUCCEED) =="
out=$(run np-allowed tools); rc=$?
echo "$out"; [ $rc -eq 0 ] && allowed=ok || allowed=bad

echo
echo "non-M5 blocked: $denied | M5 allowed: $allowed"
[ "$denied" = ok ] && [ "$allowed" = ok ] && echo "NETWORKPOLICY TEST PASSED" || { echo "NETWORKPOLICY TEST FAILED (does your CNI enforce NetworkPolicy?)"; exit 1; }
