# -*- coding: utf-8 -*-
"""AC1 + AC2 + AC3 end-to-end: single clean run of the five imports with rehearsals,
the rejected member-roster rollback (LATER_BATCH_EXISTS), and the reverse-order
rollback restoring the pre-import baseline."""
from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)

CATEGORIES = ["member_roster", "contract_ledger", "lease_ledger", "activity_record", "interaction_record"]
FILES = {
    "member_roster": "members.csv",
    "contract_ledger": "contracts.csv",
    "lease_ledger": "leases.csv",
    "activity_record": "activities.csv",
    "interaction_record": "interactions.csv",
}
EXPECTED = {  # total, applied, skipped, warned (driven by the planted defects)
    "member_roster": (30, 28, 2, 1),
    "contract_ledger": (24, 22, 2, 1),
    "lease_ledger": (20, 18, 2, 0),
    "activity_record": (18, 17, 1, 1),
    "interaction_record": (22, 20, 2, 0),
}


def _run_all_five_imports():
    batch_ids = {}
    for category in CATEGORIES:
        r = client.post(f"/api/v1/imports/{category}/rehearse", json={"source_file": FILES[category]})
        assert r.status_code == 200, r.text
        rehearsal = r.json()
        for chk in rehearsal["checks"]:
            assert chk["passed"], f"rehearsal check {chk['check_code']} failed: {chk}"
        c = client.post(f"/api/v1/imports/{category}/commit", json={"source_file": FILES[category]})
        assert c.status_code == 200, c.text
        commit = c.json()
        total, applied, skipped, warned = EXPECTED[category]
        assert (commit["total"], commit["applied"], commit["skipped"], commit["warned"]) == (total, applied, skipped, warned)
        for chk in commit["checks"]:
            assert chk["passed"], f"commit check {chk['check_code']} failed: {chk}"
        batch_ids[category] = commit["batch_id"]
    return batch_ids


def test_ac1_single_clean_run_with_rehearsals_and_checks():
    r = client.get("/api/v1/stats/table-counts")
    baseline = r.json()
    assert all(v == 0 for v in baseline.values())

    batch_ids = _run_all_five_imports()
    assert len(batch_ids) == 5

    # batch order recorded 1..5 in canonical order
    r = client.get("/api/v1/imports/batches")
    batches = r.json()
    assert [b["category"] for b in batches] == CATEGORIES
    assert [b["seq"] for b in batches] == [1, 2, 3, 4, 5]


def test_ac2_member_roster_rollback_rejected_with_later_batch_exists():
    batch_ids = _run_all_five_imports()
    r = client.post(f"/api/v1/imports/batches/{batch_ids['member_roster']}/rollback")
    assert r.status_code == 409
    body = r.json()
    assert body["code"] == "LATER_BATCH_EXISTS"
    assert body["later_batch_ids"]  # the later committed batch ids are returned
    assert len(body["later_batch_ids"]) == 4


def test_ac3_reverse_order_rollback_restores_baseline():
    r = client.get("/api/v1/stats/table-counts")
    baseline = r.json()
    batch_ids = _run_all_five_imports()

    for category in reversed(CATEGORIES):
        r = client.post(f"/api/v1/imports/batches/{batch_ids[category]}/rollback")
        assert r.status_code == 200, r.text
        report = r.json()
        assert report["status"] == "rolled_back"
        assert report["soft_deleted"] == EXPECTED[category][1]  # every applied row soft-deleted

    r = client.get("/api/v1/stats/table-counts")
    final = r.json()
    assert final == baseline, f"baseline mismatch: {baseline} vs {final}"
