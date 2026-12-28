"""File staging and source controls

Revision ID: 0005_staging
Revises: 0004_history
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0005_staging"
down_revision = "0004_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    is_mssql = op.get_context().dialect.name == "mssql"
    json_type = sa.UnicodeText().with_variant(mssql.NVARCHAR(None), "mssql")
    op.create_table(
        "job_run",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_key", sa.Unicode(length=64), nullable=False),
        sa.Column("feed_code", sa.Unicode(length=32), nullable=False),
        sa.Column("source_system", sa.Unicode(length=32), nullable=False),
        sa.Column("business_date", sa.Date(), nullable=False),
        sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("fingerprint", sa.Unicode(length=64), nullable=False),
        sa.Column("manifest_json", json_type, nullable=False),
        sa.Column("state", sa.Unicode(length=24), nullable=False),
        sa.Column("parent_run_id", sa.Uuid(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=False,
        ),
        sa.Column(
            "ended_at",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=True,
        ),
        sa.Column("row_version", sa.BigInteger(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "state IN ('VALIDATING','RECONCILING','PUBLISHING','SUCCESS','NEEDS_REVIEW','FAILED')",
            name=op.f("ck_job_run_state"),
        ),
        sa.CheckConstraint("sequence_no >= 1", name=op.f("ck_job_run_sequence")),
        sa.ForeignKeyConstraint(
            ["parent_run_id"], ["job_run.id"], name=op.f("fk_job_run_parent_run_id_job_run")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_run")),
        sa.UniqueConstraint("run_key", name=op.f("uq_job_run_run_key")),
        *(
            [sa.CheckConstraint("ISJSON(manifest_json) = 1", name=op.f("ck_job_run_manifest_json"))]
            if is_mssql
            else []
        ),
    )
    op.create_index(
        "ux_job_run_pending_window",
        "job_run",
        ["feed_code", "source_system", "sequence_no"],
        unique=True,
        sqlite_where=sa.text("state = 'RECONCILING'"),
        mssql_where=sa.text("state = 'RECONCILING'"),
    )
    op.create_table(
        "recon_result",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("expected_count", sa.Integer(), nullable=False),
        sa.Column("observed_count", sa.Integer(), nullable=False),
        sa.Column("valid_count", sa.Integer(), nullable=False),
        sa.Column("rejected_count", sa.Integer(), nullable=False),
        sa.Column(
            "expected_total",
            sa.Numeric(precision=38, scale=2).with_variant(sa.Unicode(42), "sqlite"),
            nullable=True,
        ),
        sa.Column(
            "observed_total",
            sa.Numeric(precision=38, scale=2).with_variant(sa.Unicode(42), "sqlite"),
            nullable=True,
        ),
        sa.Column("unknown_amount_count", sa.Integer(), nullable=False),
        sa.Column("scan_complete", sa.Boolean(), nullable=False),
        sa.Column("errors_json", json_type, nullable=False),
        sa.CheckConstraint(
            "expected_count >= 0 AND observed_count >= 0", name=op.f("ck_recon_result_counts")
        ),
        sa.CheckConstraint(
            "valid_count + rejected_count = observed_count", name=op.f("ck_recon_result_partition")
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["job_run.id"], name=op.f("fk_recon_result_run_id_job_run")
        ),
        sa.PrimaryKeyConstraint("run_id", name=op.f("pk_recon_result")),
        *(
            [
                sa.CheckConstraint(
                    "ISJSON(errors_json) = 1", name=op.f("ck_recon_result_errors_json")
                )
            ]
            if is_mssql
            else []
        ),
    )
    op.create_table(
        "reject_record",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("code", sa.Unicode(length=32), nullable=False),
        sa.CheckConstraint("ordinal >= 1", name=op.f("ck_reject_record_ordinal")),
        sa.ForeignKeyConstraint(
            ["run_id"], ["job_run.id"], name=op.f("fk_reject_record_run_id_job_run")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reject_record")),
        sa.UniqueConstraint("run_id", "ordinal", "code", name=op.f("uq_reject_record_run_id")),
    )
    op.create_table(
        "staging_row",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("canonical_payload_json", json_type, nullable=False),
        sa.Column("payload_hash", sa.Unicode(length=64), nullable=False),
        sa.CheckConstraint("ordinal >= 1", name=op.f("ck_staging_row_ordinal")),
        sa.ForeignKeyConstraint(
            ["run_id"], ["job_run.id"], name=op.f("fk_staging_row_run_id_job_run")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staging_row")),
        sa.UniqueConstraint("run_id", "ordinal", name=op.f("uq_staging_row_run_id")),
        *(
            [
                sa.CheckConstraint(
                    "ISJSON(canonical_payload_json) = 1", name=op.f("ck_staging_row_payload_json")
                )
            ]
            if is_mssql
            else []
        ),
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only migration; use an approved recovery snapshot")
