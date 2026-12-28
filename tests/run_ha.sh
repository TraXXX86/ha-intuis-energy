#!/usr/bin/env bash
set -euo pipefail
project="$(cd "$(dirname "$0")/.." && pwd)"
docker run --rm --network none --read-only \
  --tmpfs /tmp:rw,size=192m --tmpfs /config:rw,size=128m \
  --volume "$project/custom_components:/work/custom_components:ro" \
  --volume "$project/tests:/work/tests:ro" --workdir /work \
  --entrypoint python3 ghcr.io/home-assistant/home-assistant:2026.12.2 \
  -B tests/smoke_ha.py
