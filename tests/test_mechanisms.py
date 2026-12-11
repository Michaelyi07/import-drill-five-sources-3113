# -*- coding: utf-8 -*-
"""Mechanism tests: commit-order enforcement, rollback window/LIFO guards,
soft-delete (never physical), convention columns, and the AC4 manual comparison."""
from __future__ import annotations

import datetime
import subprocess
import sys
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.app.db import engine
from backend.app.main import app

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[1]


def _commit(category: str, fname: str):
    r = client.post(f"/api/v1/imports/{category}/commit", json={"source_file": fname})
    assert r.status_code == 200, r.text
    return r.json()


def _commit_all():
    return {
        "member_roster": _commit("member_roster", "members.csv"),
        "contract_ledger": _commit("contract_ledger", "contracts.csv"),
        "lease_ledger": _commit("lease_ledger", "leases.csv"),
        "activity_record": _commit("activity_record", "activities.csv"),
        "interaction_record": _commit("interaction_record", "interactions.csv"),
    }


def test_commit_out_of_order_rejected_with_e_batch_order():
    r = client.post("/api/v1/imports/contract_ledger/commit", json={"source_file": "contracts.csv"})
    assert r.status_code == 409
    body = r.json()
    assert body["code"] == "E_BATCH_ORDER"
    assert body["expected_category"] == "member_roster"


def test_rehearse_writes_nothing():
    r = client.post("/api/v1/imports/member_roster/rehearse", json={"source_file": "members.csv"})
    assert r.status_code == 200
    counts = client.get("/api/v1/stats/table-counts").json()
    assert all(v == 0 for v in counts.values()), "rehearsal must be a zero-side-effect dry run"


def test_unknown_batch_on_rollback():
    r = client.post(f"/api/v1/imports/batches/{uuid.uuid4()}/rollback")
    assert r.status_code == 404
    assert r.json()["code"] == "E_UNKNOWN_BATCH"


def test_rollback_of_already_rolled_back_batch_rejected():
    commits = {"member_roster": _commit("member_roster", "members.csv")}
    batch_id = commits["member_roster"]["batch_id"]
    assert client.post(f"/api/v1/imports/batches/{batch_id}/rollback").status_code == 200
    r = client.post(f"/api/v1/imports/batches/{batch_id}/rollback")
    assert r.status_code == 409
    assert r.json()["code"] == "E_NOT_COMMITTED"


def test_rollback_expired_outside_window():
    # time cannot be waited out in a test; simulate elapsed time by moving import_time back
    commits = {"member_roster": _commit("member_roster", "members.csv")}
    batch_id = commits["member_roster"]["batch_id"]
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE import_batch SET import_time = :t WHERE id = CAST(:id AS UUID)"),
            {"t": datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=8), "id": batch_id},
        )
    r = client.post(f"/api/v1/imports/batches/{batch_id}/rollback")
    assert r.status_code == 409
    assert r.json()["code"] == "ROLLBACK_EXPIRED"


def test_rollback_soft_deletes_never_physical():
    # single batch only: member_roster has no later committed batch, so LIFO allows rollback
    member = _commit("member_roster", "members.csv")
    with engine.begin() as conn:
        before = conn.execute(
            text("SELECT count(*) FROM member_roster WHERE deleted_at IS NULL")
        ).scalar()
    assert before == member["applied"] == 28
    # member_roster is the only committed batch here, so LIFO allows the rollback
    r = client.post(f"/api/v1/imports/batches/{member['batch_id']}/rollback")
    assert r.status_code == 200
    with engine.begin() as conn:
        active = conn.execute(text("SELECT count(*) FROM member_roster WHERE deleted_at IS NULL")).scalar()
        physical = conn.execute(text("SELECT count(*) FROM member_roster")).scalar()
    assert active == 0
    assert physical == 28, "rollback must soft-delete, never physically remove rows"


def test_convention_columns_present_on_business_tables():
    required = {"id", "org_id", "site_id", "created_at", "created_by", "updated_at", "deleted_at"}
    tables = ["member_roster", "contract_ledger", "lease_ledger", "activity_record", "interaction_record"]
    with engine.connect() as conn:
        for t in tables:
            cols = {
                r[0]
                for r in conn.execute(
                    text("SELECT column_name FROM information_schema.columns WHERE table_name = :t"),
                    {"t": t},
                )
            }
            missing = required - cols
            assert not missing, f"{t} missing convention columns: {missing}"


def test_amount_columns_are_integer_cents_bigint():
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT table_name, column_name, data_type FROM information_schema.columns "
                "WHERE (table_name, column_name) IN (('contract_ledger','amount_cents'), "
                "('lease_ledger','monthly_rent_cents'))"
            )
        ).all()
    assert {(r[0], r[1], r[2]) for r in rows} == {
        ("contract_ledger", "amount_cents", "bigint"),
        ("lease_ledger", "monthly_rent_cents", "bigint"),
    }


def test_ac4_manual_covers_all_issue_codes_both_directions():
    result = subprocess.run(
        [sys.executable, "tools/check_issue_codes.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert result.returncode == 0, f"AC4 comparison script failed:\n{result.stdout}\n{result.stderr}"
    assert "PASS" in result.stdout
