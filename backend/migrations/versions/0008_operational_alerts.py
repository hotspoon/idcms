"""Durable masked operational alerts.

Revision ID: 0008_operational_alerts
Revises: 0007_operation_keys
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0008_operational_alerts"
down_revision = "0007_operation_keys"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "operational_alert",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("severity", sa.Unicode(16), nullable=False),
        sa.Column("code", sa.Unicode(64), nullable=False),
        sa.Column("message", sa.Unicode(256), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=False,
        ),
        sa.Column(
            "acknowledged_at",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["job_run.id"], name=op.f("fk_operational_alert_run_id_job_run")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_operational_alert")),
        sa.UniqueConstraint("run_id", "code", name=op.f("uq_operational_alert_run_id")),
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only migration; use an approved recovery snapshot")
