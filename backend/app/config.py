# -*- coding: utf-8 -*-
"""Environment-only configuration (unified technical conventions: config/secrets come
exclusively from environment variables; no secret has a hard-coded default)."""
from __future__ import annotations

import os

DATABASE_URL: str = os.environ["DATABASE_URL"]
REDIS_URL: str = os.environ.get("REDIS_URL", "redis://redis:6379/0")
IMPORT_DATA_DIR: str = os.environ.get("IMPORT_DATA_DIR", "/data/samples")
# rollback window in days (import operations manual section: rollback process and deadline)
IMPORT_ROLLBACK_DAYS: int = int(os.environ.get("IMPORT_ROLLBACK_DAYS", "7"))
