#!/bin/bash
#
# push-arm64.sh <registry namespace> <local image> <repository name> [<local base image>]
#
# Push one locally built arm64 image as <namespace>/<repository name>:latest, for the registry
# named by ARM64_REGISTRY.
#  - Refuses unless the image is arm64.
#  - Refuses unless the repository does not exist on Docker Hub, or is listed in ./created.txt
#    (the names this script created earlier), so an existing repository is never written to.
#  - With a base image (a lab image): adds the version and base labels and the base_image<id>
#    tag that distrib/publish.py gives a published lab image.
#  - After the push, removes the local tag, pulls the image back and checks it is arm64.
#  - Exit 9 on a registry rate limit: the caller should stop, not retry.
# Appends "name digest size" to ./pushed.txt.  Log in first; the script handles no credentials.
#
set -uo pipefail
ns=${1:?namespace}; src=${2:?local image}; name=${3:?repository name}; base=${4:-}; dst=$ns/$name
VERSION=${FRAMEWORK_VERSION:-3}
touch created.txt
if ! grep -qxF "$name" created.txt; then
  code=$(curl -s -o /dev/null -w '%{http_code}' "https://hub.docker.com/v2/repositories/$ns/$name/")
  [ "$code" = 404 ] || { echo "refusing: $dst exists or could not be checked (HTTP $code)"; exit 3; }
fi
arch=$(docker image inspect -f '{{.Architecture}}' "$src") || exit 4
[ "$arch" = arm64 ] || { echo "refusing: $src is $arch, not arm64"; exit 4; }
tags="latest"
if [ -n "$base" ]; then
  base_id=$(docker images -f=reference="$base:latest" -q)
  [ -n "$base_id" ] || { echo "no local base image $base"; exit 4; }
  bname=${base##*/}; bname=${bname%.xtra}
  printf 'FROM %s\nLABEL version=%s\nLABEL base=%s/%s.%s\n' "$src" "$VERSION" "$ns" "$bname" "$base_id" \
    | docker build -q -t "$dst:latest" - >/dev/null || { echo "relabel failed: $name"; exit 5; }
  docker tag "$dst:latest" "$dst:base_image$base_id"; tags="latest base_image$base_id"
else
  docker tag "$src" "$dst:latest"
fi
for t in $tags; do
  out=$(docker push "$dst:$t" 2>&1); rc=$?
  if echo "$out" | grep -q -i 'toomanyrequests'; then echo "rate limited, stop: $name"; exit 9; fi
  [ $rc = 0 ] || { echo "push failed: $dst:$t: $(echo "$out" | tail -2)"; exit 5; }
  grep -qxF "$name" created.txt || echo "$name" >> created.txt
  [ "$t" = latest ] && digest=$(echo "$out" | grep -o 'sha256:[0-9a-f]*' | tail -1)
done
size=$(docker image inspect -f '{{.Size}}' "$dst:latest")
for t in $tags; do docker rmi "$dst:$t" >/dev/null 2>&1; done
out=$(docker pull -q "$dst:latest" 2>&1) || { echo "$out" | grep -q -i toomanyrequests && exit 9; echo "pull-back failed: $dst"; exit 6; }
back=$(docker image inspect -f '{{.Architecture}}' "$dst:latest")
docker rmi "$dst:latest" >/dev/null 2>&1
[ "$back" = arm64 ] || { echo "pulled-back $dst is $back, not arm64"; exit 6; }
echo "$name $digest $size" >> pushed.txt
echo "pushed $dst $digest (pulled back: $back)"
