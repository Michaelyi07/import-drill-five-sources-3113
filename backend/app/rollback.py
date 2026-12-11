# -*- coding: utf-8 -*-
"""LIFO rollback. Rolling back an earlier batch while a later committed batch exists
is rejected with LATER_BATCH_EXISTS (HTTP 409). Undo is soft-delete only."""
from __future__ import annotations

import datetime
import uuid

from sqlalchemy import select

from .config import IMPORT_ROLLBACK_DAYS
from .errors import ApiError
from .models import ImportBatch, ImportChangeLog
from .importer import BUSINESS_MODELS


def rollback_batch(session, batch_id) -> dict:
    batch = session.get(ImportBatch, batch_id) if batch_id else None
    if batch is None:
        raise ApiError("E_UNKNOWN_BATCH", f"import batch '{batch_id}' does not exist")
    if batch.status != "committed":
        raise ApiError("E_NOT_COMMITTED", f"batch '{batch_id}' is in status '{batch.status}', not 'committed'")
    if batch.import_time is not None:
        now = datetime.datetime.now(datetime.timezone.utc)
        itime = batch.import_time if batch.import_time.tzinfo else batch.import_time.replace(tzinfo=datetime.timezone.utc)
        if (now - itime).total_seconds() > IMPORT_ROLLBACK_DAYS * 86400:
            raise ApiError(
                "ROLLBACK_EXPIRED",
                f"batch '{batch_id}' is outside the rollback window ({IMPORT_ROLLBACK_DAYS} days)",
            )
    later = session.scalars(
        select(ImportBatch)
        .where(ImportBatch.status == "committed", ImportBatch.seq > batch.seq)
        .order_by(ImportBatch.seq.desc())
    ).all()
    if later:
        raise ApiError(
            "LATER_BATCH_EXISTS",
            "later committed batch(es) exist; roll them back first (LIFO)",
            later_batch_ids=[str(b.id) for b in later],
            later_categories=[b.category for b in later],
        )

    entries = session.scalars(
        select(ImportChangeLog)
        .where(ImportChangeLog.batch_id == batch.id, ImportChangeLog.op == "insert")
        .order_by(ImportChangeLog.replay_seq.desc())
    ).all()
    now = datetime.datetime.now(datetime.timezone.utc)
    soft_deleted = 0
    for entry in entries:
        model = BUSINESS_MODELS[entry.target_table]
        row = session.get(model, entry.target_id)
        if row is not None and row.deleted_at is None:
            row.deleted_at = now
            soft_deleted += 1
    batch.status = "rolled_back"
    batch.rolled_back_at = now
    session.commit()
    return {
        "batch_id": str(batch.id),
        "category": batch.category,
        "status": batch.status,
        "soft_deleted": soft_deleted,
        "rolled_back_at": now.isoformat(),
    }
