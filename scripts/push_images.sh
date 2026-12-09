#!/bin/sh
set -eu
TAG="${1:?commit tag required}"
REGISTRY="${REGISTRY:?set REGISTRY}"
for image in gateway store tools verdict kb niches ideation scorer model-server critic agentops orchestrator; do
  docker build -t "$REGISTRY/$image:$TAG" "services/$image"
  docker push "$REGISTRY/$image:$TAG"
done
