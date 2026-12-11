"""init: convention columns on all tables + partial unique indexes for natural keys

Revision ID: 0001_init
Revises:
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None

CONV = [
    sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False, index=True),
    sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=False, index=True),
    sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    ),
    sa.Column("created_by", sa.String(length=64), nullable=False),
    sa.Column(
        "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    ),
    sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True, index=True),
]


def _conv(natural: sa.Column):
    return [
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        *CONV,
        natural,
    ]


def upgrade() -> None:
    # unified technical conventions specify PostgreSQL 16 with pgvector. This ticket
    # stores no vectors, so on a plain PostgreSQL 16 without the extension installed
    # we skip it instead of failing (compose ships pgvector/pgvector:pg16 where it works).
    # NOTE: must run on a SEPARATE connection — a failed statement inside the migration
    # transaction would abort it, and a rollback here would discard the whole migration.
    try:
        with op.get_bind().engine.connect() as ext_conn:
            ext_conn.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector"))
            ext_conn.commit()
    except Exception:
        pass
    op.create_table(
        "member_roster",
        *_conv(sa.Column("member_no", sa.String(32), nullable=False)),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("phone", sa.String(32), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("member_level", sa.String(16), nullable=False),
        sa.Column("joined_date", sa.Date(), nullable=False),
    )
    # unique among non-soft-deleted rows only
    op.create_index(
        "uq_member_roster_member_no_active",
        "member_roster",
        ["member_no"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "contract_ledger",
        *_conv(sa.Column("contract_no", sa.String(32), nullable=False)),
        sa.Column("member_no", sa.String(32), nullable=False),
        sa.Column("enterprise_name", sa.String(255), nullable=False),
        sa.Column("contract_type", sa.String(32), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("signed_date", sa.Date(), nullable=False),
        sa.Column("expire_date", sa.Date(), nullable=False),
    )
    op.create_index("ix_contract_ledger_member_no", "contract_ledger", ["member_no"])
    op.create_index(
        "uq_contract_ledger_contract_no_active",
        "contract_ledger",
        ["contract_no"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "lease_ledger",
        *_conv(sa.Column("lease_no", sa.String(32), nullable=False)),
        sa.Column("contract_no", sa.String(32), nullable=False),
        sa.Column("space_code", sa.String(32), nullable=False),
        sa.Column("monthly_rent_cents", sa.BigInteger(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
    )
    op.create_index("ix_lease_ledger_contract_no", "lease_ledger", ["contract_no"])
    op.create_index(
        "uq_lease_ledger_lease_no_active",
        "lease_ledger",
        ["lease_no"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "activity_record",
        *_conv(sa.Column("activity_no", sa.String(32), nullable=False)),
        sa.Column("member_no", sa.String(32), nullable=False),
        sa.Column("activity_type", sa.String(32), nullable=False),
        sa.Column("held_date", sa.Date(), nullable=False),
        sa.Column("points_delta", sa.Integer(), nullable=False),
    )
    op.create_index("ix_activity_record_member_no", "activity_record", ["member_no"])
    op.create_index(
        "uq_activity_record_activity_no_active",
        "activity_record",
        ["activity_no"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "interaction_record",
        *_conv(sa.Column("interaction_no", sa.String(32), nullable=False)),
        sa.Column("member_no", sa.String(32), nullable=False),
        sa.Column("channel", sa.String(32), nullable=False),
        sa.Column("interacted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
    )
    op.create_index("ix_interaction_record_member_no", "interaction_record", ["member_no"])
    op.create_index(
        "uq_interaction_record_interaction_no_active",
        "interaction_record",
        ["interaction_no"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "import_batch",
        *_conv(sa.Column("category", sa.String(32), nullable=False)),
        sa.Column("source_file", sa.String(255), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="rehearsed"),
        sa.Column("seq", sa.Integer(), nullable=True),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("applied_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("warned_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("import_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rolled_back_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_import_batch_category", "import_batch", ["category"])

    op.create_table(
        "import_change_log",
        *_conv(sa.Column("batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("import_batch.id"), nullable=False)),
        sa.Column("target_table", sa.String(64), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("op", sa.String(16), nullable=False, server_default="insert"),
        sa.Column("before_snapshot", postgresql.JSONB(), nullable=True),
        sa.Column("after_snapshot", postgresql.JSONB(), nullable=True),
        sa.Column("replay_seq", sa.Integer(), nullable=False),
    )
    op.create_index("ix_import_change_log_batch_id", "import_change_log", ["batch_id"])

    op.create_table(
        "import_issue",
        *_conv(sa.Column("batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("import_batch.id"), nullable=False)),
        sa.Column("source_file", sa.String(255), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("issue_code", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(8), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
    )
    op.create_index("ix_import_issue_batch_id", "import_issue", ["batch_id"])

    op.create_table(
        "import_check_result",
        *_conv(sa.Column("batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("import_batch.id"), nullable=True)),
        sa.Column("check_code", sa.String(64), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("defect_related", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("expected", sa.String(64), nullable=False),
        sa.Column("actual", sa.String(64), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("detail", postgresql.JSONB(), nullable=True),
    )
    op.create_index("ix_import_check_result_batch_id", "import_check_result", ["batch_id"])


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS vector")
    for t in [
        "import_check_result",
        "import_issue",
        "import_change_log",
        "import_batch",
        "interaction_record",
        "activity_record",
        "lease_ledger",
        "contract_ledger",
        "member_roster",
    ]:
        op.drop_table(t)
