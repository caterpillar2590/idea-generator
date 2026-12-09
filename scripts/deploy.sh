#!/bin/sh
set -eu
TAG="${1:?commit tag required}"
kubectl apply -f k8s/
kubectl set image -n idea-validator deploy/gateway gateway="$REGISTRY/gateway:$TAG" 2>/dev/null || true
