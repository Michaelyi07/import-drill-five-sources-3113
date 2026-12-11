#!/usr/bin/env bash
# entrypoint: apply migrations then serve (real migration path, no create_all)
set -euo pipefail
cd /srv
alembic -c alembic.ini upgrade head
exec python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
