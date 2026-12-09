#!/bin/sh
set -eu
kubectl wait --for=condition=complete job/evaluation -n idea-validator --timeout=300s
