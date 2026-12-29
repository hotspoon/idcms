"""PTP, payment matching and simulated settlement approval tables.

Revision ID: 0010_ptp_approvals
Revises: 0009_rules_allocation
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0010_ptp_approvals"
down_revision = "0009_rules_allocation"
branch_labels = None
depends_on = None


def _dt():
    return sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql")


def upgrade():
    op.create_table(
        "promise_to_pay",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("collector_id", sa.Uuid(), nullable=False),
        sa.Column("amount_aed", sa.Numeric(19, 2), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("status", sa.Unicode(16), nullable=False),
        sa.Column("created_at", _dt(), nullable=False),
        sa.Column("supersedes_id", sa.Uuid()),
        sa.CheckConstraint("amount_aed > 0", name="ck_promise_to_pay_amount_positive"),
        sa.CheckConstraint(
            "status IN ('PENDING','ACTIVE','KEPT','PARTIAL','BROKEN','CANCELLED')",
            name="ck_promise_to_pay_status",
        ),
    )
    op.create_table(
        "payment_match",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("payment_id", sa.Uuid(), nullable=False, unique=True),
        sa.Column("promise_id", sa.Uuid(), nullable=False),
        sa.Column("matched_amount_aed", sa.Numeric(19, 2), nullable=False),
        sa.Column("matched_at", _dt(), nullable=False),
        sa.CheckConstraint("matched_amount_aed > 0", name="ck_payment_match_amount_positive"),
    )
    op.create_table(
        "approval_request",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by", sa.Uuid(), nullable=False),
        sa.Column("decided_by", sa.Uuid()),
        sa.Column("amount_aed", sa.Numeric(19, 2), nullable=False),
        sa.Column("status", sa.Unicode(16), nullable=False),
        sa.Column("created_at", _dt(), nullable=False),
        sa.Column("decided_at", _dt()),
        sa.CheckConstraint(
            "status IN ('PENDING','APPROVED','REJECTED')", name="ck_approval_request_status"
        ),
    )


def downgrade():
    raise RuntimeError("Forward-only migration; use an approved recovery snapshot")
