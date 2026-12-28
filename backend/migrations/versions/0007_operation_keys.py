"""Durable idempotency keys for operator commands.

Revision ID: 0007_operation_keys
Revises: 0006_publication
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0007_operation_keys"
down_revision = "0006_publication"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "operation_key",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("operation", sa.Unicode(64), nullable=False),
        sa.Column("key", sa.Unicode(128), nullable=False),
        sa.Column("request_hash", sa.Unicode(64), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["app_user.id"], name=op.f("fk_operation_key_actor_id_app_user")
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["job_run.id"], name=op.f("fk_operation_key_run_id_job_run")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_operation_key")),
        sa.UniqueConstraint("actor_id", "operation", "key", name=op.f("uq_operation_key_actor_id")),
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only migration; use an approved recovery snapshot")
