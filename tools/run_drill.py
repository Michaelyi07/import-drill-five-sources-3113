# -*- coding: utf-8 -*-
"""End-to-end import drill + reverse-order rollback drill against the running API.

Usage: python tools/run_drill.py [--base http://api:8000]
Exits non-zero on any assertion failure; prints raw HTTP responses for evidence.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ["member_roster", "contract_ledger", "lease_ledger", "activity_record", "interaction_record"]


def _file_for(category: str) -> str:
    return {
        "member_roster": "members.csv",
        "contract_ledger": "contracts.csv",
        "lease_ledger": "leases.csv",
        "activity_record": "activities.csv",
        "interaction_record": "interactions.csv",
    }[category]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://api:8000")
    args = parser.parse_args()
    base = args.base.rstrip("/")

    t0 = time.monotonic()
    stage_times: dict[str, float] = {}

    print("== STEP 0: baseline snapshot (non-soft-deleted counts per business table) ==")
    resp = httpx.get(f"{base}/api/v1/stats/table-counts", timeout=30)
    resp.raise_for_status()
    baseline = resp.json()
    print("baseline:", json.dumps(baseline, ensure_ascii=False))
    assert all(v == 0 for v in baseline.values()), "baseline must be empty in a clean environment"

    batch_ids: dict[str, str] = {}

    for idx, category in enumerate(CATEGORIES, start=1):
        fname = _file_for(category)
        print(f"\n== STEP {idx}.{idx}a REHEARSE {category} ({fname}) ==")
        ts = time.monotonic()
        resp = httpx.post(f"{base}/api/v1/imports/{category}/rehearse", json={"source_file": fname}, timeout=60)
        resp.raise_for_status()
        rehearsal = resp.json()
        print(f"rehearsal: total={rehearsal['total']} applied={rehearsal['applied']} skipped={rehearsal['skipped']} warned={rehearsal['warned']}")
        for issue in rehearsal["issues"]:
            print(f"  issue row={issue['row_number']} code={issue['issue_code']} severity={issue['severity']}")
        for chk in rehearsal["checks"]:
            print(f"  check {chk['check_code']} defect_related={chk['defect_related']} expected={chk['expected']} actual={chk['actual']} passed={chk['passed']}")
            assert chk["passed"], f"check {chk['check_code']} did not match its expectation"

        print(f"== STEP {idx}.{idx}b COMMIT {category} ==")
        resp = httpx.post(f"{base}/api/v1/imports/{category}/commit", json={"source_file": fname}, timeout=60)
        resp.raise_for_status()
        commit = resp.json()
        batch_ids[category] = commit["batch_id"]
        print(f"commit: batch_id={commit['batch_id']} seq={commit['seq']} applied={commit['applied']} skipped={commit['skipped']} warned={commit['warned']}")
        for chk in commit["checks"]:
            print(f"  check {chk['check_code']} defect_related={chk['defect_related']} expected={chk['expected']} actual={chk['actual']} passed={chk['passed']}")
            assert chk["passed"], f"post-commit check {chk['check_code']} failed"
        stage_times[f"{category}_rehearse+commit"] = round(time.monotonic() - ts, 3)

    # ---- AC2: rolling back the member roster batch first must be rejected ----
    print("\n== STEP 6: ROLLBACK DRILL - attempt member_roster rollback first (expect LATER_BATCH_EXISTS) ==")
    resp = httpx.post(f"{base}/api/v1/imports/batches/{batch_ids['member_roster']}/rollback", timeout=60)
    print(f"HTTP {resp.status_code} body: {resp.text}")
    assert resp.status_code == 409, f"expected HTTP 409, got {resp.status_code}"
    body = resp.json()
    assert body["code"] == "LATER_BATCH_EXISTS", f"expected code LATER_BATCH_EXISTS, got {body.get('code')}"
    assert body.get("later_batch_ids"), "later_batch_ids missing in response"

    # ---- AC3: reverse-order rollback restores the baseline ----
    print("\n== STEP 7: reverse-order rollback: interaction -> activity -> lease -> contract -> member roster ==")
    for category in reversed(CATEGORIES):
        resp = httpx.post(f"{base}/api/v1/imports/batches/{batch_ids[category]}/rollback", timeout=60)
        print(f"rollback {category}: HTTP {resp.status_code} body: {resp.text}")
        assert resp.status_code == 200, f"reverse rollback of {category} failed"
        report = resp.json()
        assert report["status"] == "rolled_back" and report["soft_deleted"] > 0

    print("\n== STEP 8: baseline assertion after full reverse rollback ==")
    resp = httpx.get(f"{base}/api/v1/stats/table-counts", timeout=30)
    resp.raise_for_status()
    final = resp.json()
    print("final counts:", json.dumps(final, ensure_ascii=False))
    for table, count in baseline.items():
        assert final[table] == count, f"table {table}: baseline={count} final={final[table]}"
    print("baseline restored: all business tables match the pre-import counts (deleted_at IS NULL)")

    total = round(time.monotonic() - t0, 3)
    print("\n== STEP 9: drill timings ==")
    print(json.dumps({"stages": stage_times, "total_seconds": total}, ensure_ascii=False, indent=2))
    print(f"\nDRILL PASSED in {total}s")


if __name__ == "__main__":
    main()
