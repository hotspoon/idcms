"""Versioned rules for scoring and allocation metadata.

Revision ID: 0009_rules_allocation
Revises: 0008_operational_alerts
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0009_rules_allocation"
down_revision = "0008_operational_alerts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rule_version",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("rule_code", sa.Unicode(64), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("state", sa.Unicode(16), nullable=False),
        sa.Column(
            "payload_json",
            sa.UnicodeText().with_variant(mssql.NVARCHAR(None), "mssql"),
            nullable=False,
        ),
        sa.Column("payload_hash", sa.Unicode(64), nullable=False),
        sa.Column(
            "effective_from", sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql")
        ),
        sa.Column(
            "effective_to", sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql")
        ),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("submitted_by", sa.Uuid()),
        sa.Column("approved_by", sa.Uuid()),
        sa.Column("approved_at", sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql")),
        sa.Column("row_version", sa.BigInteger(), server_default="1", nullable=False),
        sa.CheckConstraint("version_no >= 1", name="ck_rule_version_version_no"),
        sa.CheckConstraint(
            "state IN ('DRAFT','SUBMITTED','APPROVED','ACTIVE','REJECTED')",
            name="ck_rule_version_state",
        ),
        sa.CheckConstraint("row_version >= 1", name="ck_rule_version_row_version"),
        sa.PrimaryKeyConstraint("id", name="pk_rule_version"),
        sa.UniqueConstraint("rule_code", "version_no", name="uq_rule_version_rule_code"),
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only migration; use an approved recovery snapshot")
