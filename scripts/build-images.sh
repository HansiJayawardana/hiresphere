#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
for svc in user-service booking-service interview-service notification-service submission-service messaging-service api-gateway; do
  echo "Building hiresphere/$svc:latest"
  docker build -f docker/Dockerfile.service --build-arg SERVICE_DIR="$svc" -t "hiresphere/$svc:latest" .
done
echo "Done. Load into cluster: kind load docker-image hiresphere/user-service:latest (repeat per service)"
