# -*- coding: utf-8 -*-
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import importer, rollback
from .db import get_session
from .errors import ApiError
from .models import ImportBatch, ImportCheckResult, ImportIssue
from .parsing import CATEGORIES, DEFAULT_ORG_ID, DEFAULT_SITE_ID

router = APIRouter(prefix="/api/v1")


@router.post("/imports/{category}/rehearse")
def rehearse_import(category: str, body: dict, session: Session = Depends(get_session)):
    source_file = body.get("source_file", "")
    if not source_file:
        raise ApiError("E_MISSING_REQUIRED", "body field 'source_file' is required")
    if category not in CATEGORIES:
        raise ApiError("E_BATCH_ORDER", f"unknown category '{category}'")
    try:
        return importer.rehearse(session, category, source_file)
    finally:
        session.rollback()  # rehearsal never writes


@router.post("/imports/{category}/commit")
def commit_import(category: str, body: dict, session: Session = Depends(get_session)):
    source_file = body.get("source_file", "")
    if not source_file:
        raise ApiError("E_MISSING_REQUIRED", "body field 'source_file' is required")
    if category not in CATEGORIES:
        raise ApiError("E_BATCH_ORDER", f"unknown category '{category}'")
    return importer.commit(session, category, source_file)


@router.get("/imports/batches")
def list_batches(session: Session = Depends(get_session)):
    batches = session.scalars(select(ImportBatch).order_by(ImportBatch.seq.nulls_last())).all()
    return [
        {
            "batch_id": str(b.id),
            "category": b.category,
            "source_file": b.source_file,
            "status": b.status,
            "seq": b.seq,
            "total": b.total_rows,
            "applied": b.applied_rows,
            "skipped": b.skipped_rows,
            "warned": b.warned_rows,
            "import_time": b.import_time.isoformat() if b.import_time else None,
        }
        for b in batches
    ]


@router.get("/imports/batches/{batch_id}")
def get_batch(batch_id: str, session: Session = Depends(get_session)):
    b = session.get(ImportBatch, uuid.UUID(batch_id))
    if b is None:
        raise ApiError("E_UNKNOWN_BATCH", f"import batch '{batch_id}' does not exist")
    issues = session.scalars(select(ImportIssue).where(ImportIssue.batch_id == b.id).order_by(ImportIssue.row_number)).all()
    checks = session.scalars(select(ImportCheckResult).where(ImportCheckResult.batch_id == b.id)).all()
    return {
        "batch_id": str(b.id),
        "category": b.category,
        "source_file": b.source_file,
        "status": b.status,
        "seq": b.seq,
        "total": b.total_rows,
        "applied": b.applied_rows,
        "skipped": b.skipped_rows,
        "warned": b.warned_rows,
        "import_time": b.import_time.isoformat() if b.import_time else None,
        "issues": [
            {"row": i.row_number, "code": i.issue_code, "severity": i.severity, "message": i.message}
            for i in issues
        ],
        "checks": [
            {
                "check_code": c.check_code,
                "defect_related": c.defect_related,
                "expected": c.expected,
                "actual": c.actual,
                "passed": c.passed,
            }
            for c in checks
        ],
    }


@router.post("/imports/batches/{batch_id}/rollback")
def rollback_import_batch(batch_id: str, session: Session = Depends(get_session)):
    return rollback.rollback_batch(session, uuid.UUID(batch_id))


@router.get("/stats/table-counts")
def table_counts(session: Session = Depends(get_session)):
    return importer.baseline_counts(session)


@router.post("/admin/reset")
def admin_reset(session: Session = Depends(get_session)):
    """Test/dev helper: truncate every table (keeps schema). AC1 clean-environment runs
    use scripts/clean_env.sh (compose down -v + fresh volume + alembic) instead."""
    from sqlalchemy import text

    tables = [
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
    for t in tables:
        session.execute(text(f"TRUNCATE TABLE {t} CASCADE"))
    session.commit()
    return {"reset": True}
