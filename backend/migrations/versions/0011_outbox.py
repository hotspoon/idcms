"""Durable transactional outbox for alert and notification adapters.

Revision ID: 0011_outbox
Revises: 0010_ptp_approvals
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0011_outbox"
down_revision = "0010_ptp_approvals"
branch_labels = None
depends_on = None


def _dt():
    return sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql")


def upgrade():
    op.create_table(
        "outbox_event",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.Unicode(64), nullable=False),
        sa.Column("aggregate_type", sa.Unicode(64), nullable=False),
        sa.Column("aggregate_id", sa.Uuid(), nullable=False),
        sa.Column(
            "payload_json",
            sa.UnicodeText().with_variant(mssql.NVARCHAR(None), "mssql"),
            nullable=False,
        ),
        sa.Column("available_at", _dt(), nullable=False),
        sa.Column("delivered_at", _dt()),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_error", sa.Unicode(256)),
        sa.Column("row_version", sa.BigInteger(), server_default="1", nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_outbox_event"),
    )


def downgrade():
    raise RuntimeError("Forward-only migration; use an approved recovery snapshot")
