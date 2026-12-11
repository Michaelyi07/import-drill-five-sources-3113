# -*- coding: utf-8 -*-
"""SQLAlchemy 2 models. Every business table carries the unified convention columns:
id(UUID) / org_id / site_id / created_at / created_by / updated_at / deleted_at (soft delete);
monetary columns are integer cents (BigInteger).

Natural-key uniqueness among NON-soft-deleted rows is enforced by partial unique
indexes (postgresql_where=deleted_at IS NULL) created in the Alembic migration.
"""
from __future__ import annotations

import datetime
import uuid

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

CREATED_BY_SYSTEM = "import-drill"


class ConventionMixin:
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    site_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default=CREATED_BY_SYSTEM)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)


class MemberRoster(Base, ConventionMixin):
    __tablename__ = "member_roster"

    member_no: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    member_level: Mapped[str] = mapped_column(String(16), nullable=False)
    joined_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)


class ContractLedger(Base, ConventionMixin):
    __tablename__ = "contract_ledger"

    contract_no: Mapped[str] = mapped_column(String(32), nullable=False)
    member_no: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    enterprise_name: Mapped[str] = mapped_column(String(255), nullable=False)
    contract_type: Mapped[str] = mapped_column(String(32), nullable=False)
    amount_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)
    signed_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    expire_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)


class LeaseLedger(Base, ConventionMixin):
    __tablename__ = "lease_ledger"

    lease_no: Mapped[str] = mapped_column(String(32), nullable=False)
    contract_no: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    space_code: Mapped[str] = mapped_column(String(32), nullable=False)
    monthly_rent_cents: Mapped[int] = mapped_column(BigInteger, nullable=False)
    start_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    end_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)


class ActivityRecord(Base, ConventionMixin):
    __tablename__ = "activity_record"

    activity_no: Mapped[str] = mapped_column(String(32), nullable=False)
    member_no: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    activity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    held_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    points_delta: Mapped[int] = mapped_column(Integer, nullable=False)


class InteractionRecord(Base, ConventionMixin):
    __tablename__ = "interaction_record"

    interaction_no: Mapped[str] = mapped_column(String(32), nullable=False)
    member_no: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    interacted_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)


class ImportBatch(Base, ConventionMixin):
    __tablename__ = "import_batch"

    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_file: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="rehearsed")
    seq: Mapped[int | None] = mapped_column(Integer, nullable=True)  # commit order, 1-based
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    applied_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warned_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    import_time: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rolled_back_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ImportChangeLog(Base, ConventionMixin):
    __tablename__ = "import_change_log"

    batch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("import_batch.id"), nullable=False, index=True
    )
    target_table: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    op: Mapped[str] = mapped_column(String(16), nullable=False, default="insert")
    before_snapshot: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    after_snapshot: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    replay_seq: Mapped[int] = mapped_column(Integer, nullable=False)  # DESC replay order


class ImportIssue(Base, ConventionMixin):
    __tablename__ = "import_issue"

    batch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("import_batch.id"), nullable=False, index=True
    )
    source_file: Mapped[str] = mapped_column(String(255), nullable=False)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-based data row (header excluded)
    issue_code: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(8), nullable=False)  # fail | warn
    message: Mapped[str] = mapped_column(Text, nullable=False)


class ImportCheckResult(Base, ConventionMixin):
    __tablename__ = "import_check_result"

    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("import_batch.id"), nullable=True, index=True
    )
    check_code: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    defect_related: Mapped[bool] = mapped_column(nullable=False, default=False)
    expected: Mapped[str] = mapped_column(String(64), nullable=False)
    actual: Mapped[str] = mapped_column(String(64), nullable=False)
    passed: Mapped[bool] = mapped_column(nullable=False)
    detail: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
