#!/bin/sh
set -eu
TAG="${1:?commit tag required}"
REGISTRY="${REGISTRY:?set REGISTRY (for example docker.io/your-namespace)}"
IMAGE_PREFIX="${IMAGE_PREFIX:-idea-generator}"
NAMESPACE=idea-validator

kubectl apply -f k8s/namespace.yaml
if ! kubectl get secret idea-secrets -n "$NAMESPACE" >/dev/null 2>&1; then
  echo "Missing secret $NAMESPACE/idea-secrets; create it using docs/secrets.example.yaml as a field reference." >&2
  exit 1
fi

kubectl create configmap verdict-config -n "$NAMESPACE" \
  --from-file=verdict.json=config/verdict.json --dry-run=client -o yaml | kubectl apply -f -
kubectl create configmap tools-config -n "$NAMESPACE" \
  --from-file=tools.json=config/tools.json --dry-run=client -o yaml | kubectl apply -f -

kubectl apply -f k8s/postgres.yaml -f k8s/redis.yaml
kubectl apply -f k8s/store.yaml -f k8s/tools.yaml -f k8s/verdict.yaml -f k8s/modules.yaml
kubectl apply -f k8s/networkpolicy.yaml

for app in gateway orchestrator store tools kb niches ideation scorer model-server verdict critic agentops; do
  image="$REGISTRY/$IMAGE_PREFIX-$app:$TAG"
  if [ "$app" = store ]; then
    kubectl set image -n "$NAMESPACE" deployment/store store="$image" migrate="$image"
  else
    kubectl set image -n "$NAMESPACE" "deployment/$app" "$app=$image"
  fi
done

kubectl rollout status -n "$NAMESPACE" deployment/gateway --timeout=180s
