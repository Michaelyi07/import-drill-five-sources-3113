# -*- coding: utf-8 -*-
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# config comes exclusively from env; DATABASE_URL must point at a real PostgreSQL 16
if "DATABASE_URL" not in os.environ:
    raise RuntimeError(
        "DATABASE_URL is not set; tests require a real PostgreSQL 16 "
        "(run inside docker compose: docker compose run --rm api pytest, or set DATABASE_URL)"
    )
os.environ.setdefault("IMPORT_DATA_DIR", str(ROOT / "data" / "samples"))
os.environ.setdefault("IMPORT_ROLLBACK_DAYS", "7")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import text  # noqa: E402

from backend.app.db import engine  # noqa: E402

TABLES = [
    "import_check_result",
    "import_issue",
    "import_change_log",
    "import_batch",
    "interaction_record",
    "activity_record",
    "lease_ledger",
    "contract_ledger",
    "member_roster",
]


@pytest.fixture(scope="session", autouse=True)
def migrated_schema():
    """Schema comes from the real Alembic migration path (no create_all anywhere)."""
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_tables():
    with engine.begin() as conn:
        for t in TABLES:
            conn.execute(text(f"TRUNCATE TABLE {t} CASCADE"))
    yield
