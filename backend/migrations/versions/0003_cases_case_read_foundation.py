"""case read foundation

Revision ID: 0003_cases
Revises: 0002_session
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0003_cases"
down_revision = "0002_session"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customer",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_system", sa.Unicode(length=32), nullable=False),
        sa.Column("external_customer_id", sa.Unicode(length=64), nullable=False),
        sa.Column("display_name", sa.Unicode(length=128), nullable=False),
        sa.Column("preferred_language", sa.Unicode(length=16), nullable=False),
        sa.Column("row_version", sa.BigInteger(), server_default="1", nullable=False),
        sa.CheckConstraint("row_version >= 1", name=op.f("ck_customer_version")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_customer")),
        sa.UniqueConstraint(
            "source_system", "external_customer_id", name=op.f("uq_customer_source_system")
        ),
    )
    op.create_table(
        "account",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("source_system", sa.Unicode(length=32), nullable=False),
        sa.Column("external_account_id", sa.Unicode(length=64), nullable=False),
        sa.Column("product_code", sa.Unicode(length=32), nullable=False),
        sa.Column("currency", sa.Unicode(length=3), server_default="AED", nullable=False),
        sa.Column("status", sa.Unicode(length=32), nullable=False),
        sa.Column("row_version", sa.BigInteger(), server_default="1", nullable=False),
        sa.CheckConstraint("currency = 'AED'", name=op.f("ck_account_currency")),
        sa.CheckConstraint("row_version >= 1", name=op.f("ck_account_version")),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customer.id"], name=op.f("fk_account_customer_id_customer")
        ),
        sa.ForeignKeyConstraint(["team_id"], ["team.id"], name=op.f("fk_account_team_id_team")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_account")),
        sa.UniqueConstraint(
            "source_system", "external_account_id", name=op.f("uq_account_source_system")
        ),
    )
    op.create_index(op.f("ix_account_team_id"), "account", ["team_id"], unique=False)
    op.create_table(
        "loan_snapshot",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("report_date", sa.Date(), nullable=False),
        sa.Column("source_revision", sa.Integer(), nullable=False),
        sa.Column("oldest_unpaid_due_date", sa.Date(), nullable=True),
        sa.Column("overdue_amount", sa.Numeric(precision=19, scale=2), nullable=False),
        sa.Column("outstanding_amount", sa.Numeric(precision=19, scale=2), nullable=False),
        sa.Column("dpd", sa.Integer(), nullable=False),
        sa.Column("source_run_id", sa.Uuid(), nullable=False),
        sa.Column(
            "received_at",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=False,
        ),
        sa.Column("payload_hash", sa.Unicode(length=64), nullable=False),
        sa.CheckConstraint(
            "(overdue_amount = 0 AND dpd = 0) OR "
            "(overdue_amount > 0 AND oldest_unpaid_due_date IS NOT NULL "
            "AND oldest_unpaid_due_date <= report_date)",
            name=op.f("ck_loan_snapshot_due_date"),
        ),
        sa.CheckConstraint(
            "overdue_amount >= 0 AND outstanding_amount >= 0 AND dpd >= 0",
            name=op.f("ck_loan_snapshot_amounts"),
        ),
        sa.CheckConstraint("source_revision >= 1", name=op.f("ck_loan_snapshot_revision")),
        sa.ForeignKeyConstraint(
            ["account_id"], ["account.id"], name=op.f("fk_loan_snapshot_account_id_account")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_loan_snapshot")),
        sa.UniqueConstraint("account_id", "id", name="uq_snapshot_account_id"),
        sa.UniqueConstraint(
            "account_id", "report_date", "source_revision", name=op.f("uq_loan_snapshot_account_id")
        ),
    )
    op.create_table(
        "case_record",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column(
            "opened_at",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=False,
        ),
        sa.Column(
            "closed_at",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=True,
        ),
        sa.Column("status", sa.Unicode(length=16), nullable=False),
        sa.Column("row_version", sa.BigInteger(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "(status = 'OPEN' AND closed_at IS NULL) OR "
            "(status = 'CURED' AND closed_at IS NOT NULL AND closed_at >= opened_at)",
            name=op.f("ck_case_record_lifecycle"),
        ),
        sa.CheckConstraint("row_version >= 1", name=op.f("ck_case_record_version")),
        sa.ForeignKeyConstraint(
            ["account_id", "snapshot_id"],
            ["loan_snapshot.account_id", "loan_snapshot.id"],
            name=op.f("fk_case_record_account_id_loan_snapshot"),
        ),
        sa.ForeignKeyConstraint(
            ["account_id"], ["account.id"], name=op.f("fk_case_record_account_id_account")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_case_record")),
    )
    op.create_index(
        "ux_case_open",
        "case_record",
        ["account_id"],
        unique=True,
        sqlite_where=sa.text("closed_at IS NULL"),
        mssql_where=sa.text("closed_at IS NULL"),
    )
    op.create_table(
        "assignment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("collector_id", sa.Uuid(), nullable=False),
        sa.Column(
            "assigned_at",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=False,
        ),
        sa.Column(
            "ended_at",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=True,
        ),
        sa.Column("reason", sa.Unicode(length=128), nullable=False),
        sa.CheckConstraint(
            "ended_at IS NULL OR ended_at >= assigned_at", name=op.f("ck_assignment_interval")
        ),
        sa.ForeignKeyConstraint(
            ["case_id"], ["case_record.id"], name=op.f("fk_assignment_case_id_case_record")
        ),
        sa.ForeignKeyConstraint(
            ["collector_id"], ["app_user.id"], name=op.f("fk_assignment_collector_id_app_user")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assignment")),
    )
    op.create_index("ix_assignment_load", "assignment", ["collector_id", "ended_at"], unique=False)
    op.create_index(
        "ux_assignment_active",
        "assignment",
        ["case_id"],
        unique=True,
        sqlite_where=sa.text("ended_at IS NULL"),
        mssql_where=sa.text("ended_at IS NULL"),
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only revision; restore an approved isolated backup instead.")
