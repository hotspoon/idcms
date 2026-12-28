"""Verified feed publication, checkpoints, leases and immutable payment facts.

Revision ID: 0006_publication
Revises: 0005_staging
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0006_publication"
down_revision = "0005_staging"
branch_labels = None
depends_on = None


def _utc():
    return sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql")


def upgrade() -> None:
    op.create_table(
        "feed_checkpoint",
        sa.Column("feed_code", sa.Unicode(32), nullable=False),
        sa.Column("source_system", sa.Unicode(32), nullable=False),
        sa.Column("sequence_no", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("run_id", sa.Uuid(), nullable=True),
        sa.Column("updated_at", _utc(), nullable=False),
        sa.CheckConstraint("sequence_no >= 0", name=op.f("ck_feed_checkpoint_sequence")),
        sa.ForeignKeyConstraint(
            ["run_id"], ["job_run.id"], name=op.f("fk_feed_checkpoint_run_id_job_run")
        ),
        sa.PrimaryKeyConstraint("feed_code", "source_system", name=op.f("pk_feed_checkpoint")),
    )
    op.create_table(
        "feed_lease",
        sa.Column("feed_code", sa.Unicode(32), nullable=False),
        sa.Column("source_system", sa.Unicode(32), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False, server_default="1"),
        sa.Column("expires_at", _utc(), nullable=False),
        sa.PrimaryKeyConstraint("feed_code", "source_system", name=op.f("pk_feed_lease")),
    )
    op.create_table(
        "payment_fact",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_system", sa.Unicode(32), nullable=False),
        sa.Column("external_payment_id", sa.Unicode(64), nullable=False),
        sa.Column("external_account_id", sa.Unicode(64), nullable=False),
        sa.Column("event_type", sa.Unicode(16), nullable=False),
        sa.Column("effective_at", _utc(), nullable=False),
        sa.Column("amount_signed_aed", sa.Numeric(19, 2), nullable=False),
        sa.Column("reverses_external_payment_id", sa.Unicode(64), nullable=True),
        sa.Column("source_run_id", sa.Uuid(), nullable=False),
        sa.Column("payload_hash", sa.Unicode(64), nullable=False),
        sa.CheckConstraint("amount_signed_aed <> 0", name=op.f("ck_payment_fact_nonzero")),
        sa.ForeignKeyConstraint(
            ["source_run_id"], ["job_run.id"], name=op.f("fk_payment_fact_source_run_id_job_run")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payment_fact")),
        sa.UniqueConstraint(
            "source_system", "external_payment_id", name=op.f("uq_payment_fact_source_system")
        ),
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only migration; use an approved recovery snapshot")
