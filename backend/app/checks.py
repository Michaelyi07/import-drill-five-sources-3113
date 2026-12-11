# -*- coding: utf-8 -*-
"""Reconciliation checks. Non-defect checks must pass; defect-related checks must
match the expectations stored in data/answer_key.json (expected failure or warning)."""
from __future__ import annotations

import json
from pathlib import Path

from .parsing import data_dir


def load_answer_key() -> dict:
    path = data_dir() / "answer_key.json"
    if not path.is_file():
        raise FileNotFoundError("answer_key.json not found in IMPORT_DATA_DIR")
    return json.loads(path.read_text(encoding="utf-8"))


def build_check_results(category: str, source_file: str, stats: dict, issues: list[dict], answer_key: dict) -> list[dict]:
    """Build the check list for one rehearsal/commit of a category.

    Check rows follow the order: accounting -> issue profile -> per-defect items.
    expected/actual are severity-like strings: "pass" / "fail" / "warn" / "absent" / "mismatch".
    """
    checks: list[dict] = []
    ak_entry = answer_key.get(source_file, {})
    planted = [(int(d["row"]), d["code"], d["severity"]) for d in ak_entry.get("planted_defects", [])]

    # 1) row accounting: total == applied + skipped (no row lost)
    ok = stats["total"] == stats["applied"] + stats["skipped"]
    checks.append(
        {
            "check_code": "CHK_ROW_ACCOUNTING",
            "category": category,
            "defect_related": False,
            "expected": "pass",
            "actual": "pass" if ok else "mismatch",
            "passed": ok,
            "detail": {k: stats[k] for k in ("total", "applied", "skipped", "warned")},
        }
    )

    # 2) issue profile vs answer_key (defect-related)
    actual_set = sorted((i["row_number"], i["issue_code"], i["severity"]) for i in issues)
    match = sorted(planted) == actual_set
    checks.append(
        {
            "check_code": "CHK_ISSUE_PROFILE",
            "category": category,
            "defect_related": True,
            "expected": f"{len(planted)} planted defects per answer_key",
            "actual": f"{len(actual_set)} issues observed",
            "passed": match,
            "detail": {"expected": sorted(planted), "actual": actual_set},
        }
    )

    # 3) one check item per planted defect: expected failure or warning per answer_key
    for row_no, code, severity in planted:
        fired = any(i["row_number"] == row_no and i["issue_code"] == code and i["severity"] == severity for i in issues)
        actual_sev = severity if fired else "absent"
        checks.append(
            {
                "check_code": f"CHK_DEF_R{row_no}_{code}",
                "category": category,
                "defect_related": True,
                "expected": severity,
                "actual": actual_sev,
                "passed": actual_sev == severity,
                "detail": {"source_row": row_no, "issue_code": code},
            }
        )
    return checks


def natural_key_unique_check(category: str, session, model, natural_col: str) -> dict:
    """Post-commit check: no duplicated natural key among non-soft-deleted rows (SQL-side)."""
    from sqlalchemy import func, select

    col = getattr(model, natural_col)
    dup_count = (
        session.execute(
            select(func.count())
            .select_from(model)
            .where(model.deleted_at.is_(None))
            .group_by(col)
            .having(func.count() > 1)
        ).scalar()
        or 0
    )
    passed = dup_count == 0
    return {
        "check_code": "CHK_NATURAL_KEY_UNIQUE",
        "category": category,
        "defect_related": False,
        "expected": "pass",
        "actual": "pass" if passed else "mismatch",
        "passed": passed,
        "detail": {"duplicate_key_groups": int(dup_count)},
    }
