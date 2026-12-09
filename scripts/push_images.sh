#!/bin/sh
set -eu
TAG="${1:?commit tag required}"
REGISTRY="${REGISTRY:?set REGISTRY (for example docker.io/your-namespace)}"
IMAGE_PREFIX="${IMAGE_PREFIX:-idea-generator}"
actual_tag="$(git rev-parse --short=7 HEAD)"
if [ "$TAG" != "$actual_tag" ]; then
  echo "tag $TAG does not match checked-out commit $actual_tag" >&2
  exit 1
fi
for image in gateway store tools verdict kb niches ideation scorer model-server critic agentops orchestrator eval; do
  target="$REGISTRY/$IMAGE_PREFIX-$image:$TAG"
  context="services/$image"
  if [ "$image" = eval ]; then
    context="eval"
  fi
  docker build -t "$target" "$context"
  docker push "$target"
done
