# -*- coding: utf-8 -*-
"""Rehearse / commit / baseline logic. The commit order is enforced mechanically:
member roster -> contract ledger -> lease ledger -> activity record -> interaction record."""
from __future__ import annotations

import datetime
import uuid

from sqlalchemy import func, select

from .checks import build_check_results, natural_key_unique_check
from .errors import ApiError
from .issues import CATEGORY_ORDER
from .models import (
    CREATED_BY_SYSTEM,
    ContractLedger,
    ImportBatch,
    ImportChangeLog,
    ImportCheckResult,
    ImportIssue,
    InteractionRecord,
    LeaseLedger,
    MemberRoster,
    ActivityRecord,
)
from .parsing import CATEGORIES, DEFAULT_ORG_ID, DEFAULT_SITE_ID, read_rows, validate_category

BUSINESS_MODELS = {
    "member_roster": MemberRoster,
    "contract_ledger": ContractLedger,
    "lease_ledger": LeaseLedger,
    "activity_record": ActivityRecord,
    "interaction_record": InteractionRecord,
}

ROW_TO_MODEL_COLUMNS: dict[str, dict[str, list[str]]] = {
    "member_roster": {"plain": ["member_no", "name", "phone", "email", "member_level"], "money": [], "int": []},
    "contract_ledger": {"plain": ["contract_no", "member_no", "enterprise_name", "contract_type"], "money": ["amount_cents"], "int": []},
    "lease_ledger": {"plain": ["lease_no", "contract_no", "space_code"], "money": ["monthly_rent_cents"], "int": []},
    "activity_record": {"plain": ["activity_no", "member_no", "activity_type"], "money": [], "int": ["points_delta"]},
    "interaction_record": {"plain": ["interaction_no", "member_no", "channel", "summary"], "money": [], "int": []},
}


def _member_exists(session, member_no: str) -> bool:
    stmt = select(func.count()).select_from(MemberRoster).where(
        MemberRoster.member_no == member_no, MemberRoster.deleted_at.is_(None)
    )
    return (session.execute(stmt).scalar() or 0) > 0


def _contract_exists(session, contract_no: str) -> bool:
    stmt = select(func.count()).select_from(ContractLedger).where(
        ContractLedger.contract_no == contract_no, ContractLedger.deleted_at.is_(None)
    )
    return (session.execute(stmt).scalar() or 0) > 0


def next_expected_category(session) -> str | None:
    committed = set(
        session.scalars(select(ImportBatch.category).where(ImportBatch.status == "committed")).all()
    )
    for cat in CATEGORY_ORDER:
        if cat not in committed:
            return cat
    return None


def _validate_source_file(category: str, source_file: str) -> None:
    spec = CATEGORIES.get(category)
    if spec is None:
        raise ApiError("E_BATCH_ORDER", f"unknown category '{category}'")
    if source_file != spec["file"]:
        raise ApiError("E_BATCH_ORDER", f"category '{category}' expects source file '{spec['file']}', got '{source_file}'")


def rehearse(session, category: str, source_file: str) -> dict:
    """Dry run: parse, validate and build checks. No business rows are written."""
    _validate_source_file(category, source_file)
    rows = read_rows(source_file)
    result = validate_category(
        category,
        rows,
        member_exists=lambda ref: _member_exists(session, ref),
        contract_exists=lambda ref: _contract_exists(session, ref),
    )
    answer_key = _load_answer_key_safe()
    stats = {
        "total": result["total"],
        "applied": len(result["applied"]),
        "skipped": result["skipped"],
        "warned": result["warned"],
    }
    checks = build_check_results(category, source_file, stats, result["issues"], answer_key)
    return {
        "category": category,
        "source_file": source_file,
        **stats,
        "issues": result["issues"],
        "checks": checks,
    }


def _load_answer_key_safe() -> dict:
    from .checks import load_answer_key

    return load_answer_key()


def commit(session, category: str, source_file: str) -> dict:
    expected = next_expected_category(session)
    if expected is None:
        raise ApiError("E_BATCH_ORDER", "all five categories are already committed")
    if category != expected:
        raise ApiError(
            "E_BATCH_ORDER",
            f"commit order violated: expected '{expected}', got '{category}'",
            expected_category=expected,
        )
    _validate_source_file(category, source_file)
    rows = read_rows(source_file)
    result = validate_category(
        category,
        rows,
        member_exists=lambda ref: _member_exists(session, ref),
        contract_exists=lambda ref: _contract_exists(session, ref),
    )
    answer_key = _load_answer_key_safe()
    stats = {
        "total": result["total"],
        "applied": len(result["applied"]),
        "skipped": result["skipped"],
        "warned": result["warned"],
    }
    checks = build_check_results(category, source_file, stats, result["issues"], answer_key)

    spec = CATEGORIES[category]
    now = datetime.datetime.now(datetime.timezone.utc)
    committed_cnt = len(session.scalars(select(ImportBatch.id).where(ImportBatch.status == "committed")).all())
    batch = ImportBatch(
        org_id=uuid.UUID(DEFAULT_ORG_ID),
        site_id=uuid.UUID(DEFAULT_SITE_ID),
        created_by=CREATED_BY_SYSTEM,
        category=category,
        source_file=source_file,
        status="committed",
        seq=committed_cnt + 1,
        total_rows=result["total"],
        applied_rows=len(result["applied"]),
        skipped_rows=result["skipped"],
        warned_rows=result["warned"],
        import_time=now,
    )
    session.add(batch)
    session.flush()  # batch.id available

    model = BUSINESS_MODELS[category]
    colmap = ROW_TO_MODEL_COLUMNS[category]
    replay_seq = 0
    inserted_ids: list[uuid.UUID] = []
    failed_rows = {(i["row_number"]) for i in result["issues"] if i["severity"] == "fail"}

    for row in result["applied"]:
        replay_seq += 1
        obj = model(
            org_id=uuid.UUID(DEFAULT_ORG_ID),
            site_id=uuid.UUID(DEFAULT_SITE_ID),
            created_by="sample-generator",
        )
        for col in colmap["plain"]:
            setattr(obj, col, row.get(col) or None)
        for col in colmap["money"] + colmap["int"]:
            setattr(obj, col, int(row[col]) if row.get(col) else None)
        for col in spec["date_cols"]:
            setattr(obj, col, datetime.date.fromisoformat(row[col]) if row.get(col) else None)
        for col in spec.get("datetime_cols", []):
            setattr(obj, col, datetime.datetime.fromisoformat(row[col]) if row.get(col) else None)
        session.add(obj)
        session.flush()
        inserted_ids.append(obj.id)
        session.add(
            ImportChangeLog(
                org_id=uuid.UUID(DEFAULT_ORG_ID),
                site_id=uuid.UUID(DEFAULT_SITE_ID),
                created_by=CREATED_BY_SYSTEM,
                batch_id=batch.id,
                target_table=spec["table"],
                target_id=obj.id,
                op="insert",
                before_snapshot=None,
                after_snapshot={"natural_key": row[spec["natural_key"]]},
                replay_seq=replay_seq,
            )
        )

    for issue in result["issues"]:
        session.add(
            ImportIssue(
                org_id=uuid.UUID(DEFAULT_ORG_ID),
                site_id=uuid.UUID(DEFAULT_SITE_ID),
                created_by=CREATED_BY_SYSTEM,
                batch_id=batch.id,
                source_file=source_file,
                row_number=issue["row_number"],
                issue_code=issue["issue_code"],
                severity=issue["severity"],
                message=issue["message"],
            )
        )

    # failed rows are excluded from applied; sanity-assert the partition here too
    assert len(result["applied"]) + len(failed_rows) == result["total"]
    for check in checks:
        session.add(
            ImportCheckResult(
                org_id=uuid.UUID(DEFAULT_ORG_ID),
                site_id=uuid.UUID(DEFAULT_SITE_ID),
                created_by=CREATED_BY_SYSTEM,
                batch_id=batch.id,
                check_code=check["check_code"],
                category=check["category"],
                defect_related=check["defect_related"],
                expected=check["expected"],
                actual=check["actual"],
                passed=check["passed"],
                detail=check["detail"],
            )
        )
    # post-commit SQL-side uniqueness check among non-soft-deleted rows
    post_check = natural_key_unique_check(category, session, model, spec["natural_key"])
    checks.append(post_check)
    session.add(
        ImportCheckResult(
            org_id=uuid.UUID(DEFAULT_ORG_ID),
            site_id=uuid.UUID(DEFAULT_SITE_ID),
            created_by=CREATED_BY_SYSTEM,
            batch_id=batch.id,
            check_code=post_check["check_code"],
            category=post_check["category"],
            defect_related=False,
            expected=post_check["expected"],
            actual=post_check["actual"],
            passed=post_check["passed"],
            detail=post_check["detail"],
        )
    )

    session.commit()
    _cache_commit(category, batch.seq or 0)
    return {
        "batch_id": str(batch.id),
        "category": category,
        "source_file": source_file,
        "status": batch.status,
        "seq": batch.seq,
        "total": batch.total_rows,
        "applied": batch.applied_rows,
        "skipped": batch.skipped_rows,
        "warned": batch.warned_rows,
        "checks": [
            {k: c[k] for k in ("check_code", "defect_related", "expected", "actual", "passed")}
            for c in checks
        ],
    }


def _cache_commit(category: str, seq: int) -> None:
    """Best-effort Redis side-record of the committed sequence (drill progress)."""
    try:
        import redis as redis_lib

        from . import config

        client = redis_lib.Redis.from_url(config.REDIS_URL, socket_connect_timeout=2, socket_timeout=2)
        client.hset("drill:committed_seq", category, seq)
    except Exception:
        # Redis is an auxiliary cache; import correctness never depends on it
        pass


def baseline_counts(session) -> dict[str, int]:
    """Non-soft-deleted row count per business table (rollback baseline)."""
    out: dict[str, int] = {}
    for cat, model in BUSINESS_MODELS.items():
        out[cat] = int(
            session.execute(
                select(func.count()).select_from(model).where(model.deleted_at.is_(None))
            ).scalar()
            or 0
        )
    return out
