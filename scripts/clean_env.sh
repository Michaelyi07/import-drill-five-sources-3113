#!/usr/bin/env bash
# Clean environment: tear down volumes, rebuild, wait for a fresh schema, then verify health.
# AC1 evidence: the whole e2e drill runs once against this fresh stack.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== docker compose down -v (drop volumes = drop schema) =="
docker compose down -v

echo "== docker compose up -d --build =="
docker compose up -d --build

echo "== wait for /healthz (fresh volume, alembic runs in entrypoint) =="
for i in $(seq 1 60); do
  if curl -sf "http://127.0.0.1:${API_PORT:-18000}/healthz" | grep -q '"status":"ok"'; then
    echo "healthz ok after attempt $i"
    break
  fi
  sleep 2
  if [ "$i" = "60" ]; then echo "healthz did not become ok in time"; exit 1; fi
done

echo "== clean environment ready =="
docker compose ps
