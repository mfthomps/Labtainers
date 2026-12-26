#!/bin/bash
#
# Save arm64 images from the local Docker image store as tar files for the appliance, which loads
# them at first boot (labtainer-seed.service).  Until arm64 images are published in a registry,
# this is how the appliance gets labs it can run.
#
#   seed-images.sh <dir> <lab> [<lab> ...]
#
# Saves, under the registry name in ARM64_REGISTRY (default ssdollahite), every image of the
# named labs, the labtainer.* base images they derive from, and labtainer.grader2 if present.
#
set -euo pipefail
DIR="${1:?output directory}"; shift
REG="${ARM64_REGISTRY:-ssdollahite}"
mkdir -p "$DIR"
imgs=()
for lab in "$@"; do
  for i in $(docker images --format '{{.Repository}}' | grep -E "^$REG/$lab\.[^/]+\.student$" | sort -u); do imgs+=("$i"); done
done
[ "${#imgs[@]}" -gt 0 ] || { echo "no images named $REG/<lab>.<container>.student for: $*"; exit 1; }
for i in $(docker images --format '{{.Repository}}' | grep -E "^$REG/labtainer\.(grader2|base|base2|network|network2|network\.ssh|network\.ssh2|wireshark|wireshark2|firefox)$" | sort -u); do imgs+=("$i"); done
for i in "${imgs[@]}"; do
  a=$(docker image inspect -f '{{.Architecture}}' "$i:latest")
  [ "$a" = arm64 ] || { echo "$i is $a, not arm64"; exit 1; }
done
echo "saving ${#imgs[@]} images to $DIR/labtainer-arm64-images.tar"
docker save -o "$DIR/labtainer-arm64-images.tar" "${imgs[@]/%/:latest}"
printf '%s\n' "${imgs[@]}" > "$DIR/labtainer-arm64-images.txt"
ls -la "$DIR"
