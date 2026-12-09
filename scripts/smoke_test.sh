#!/bin/sh
set -eu
kubectl get deploy -n idea-validator
kubectl rollout status deploy/store -n idea-validator --timeout=120s
