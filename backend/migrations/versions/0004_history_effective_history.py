"""effective history

Revision ID: 0004_history
Revises: 0003_cases
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0004_history"
down_revision = "0003_cases"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customer_history",
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column(
            "valid_from_utc",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=False,
        ),
        sa.Column(
            "valid_to_utc",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=True,
        ),
        sa.Column("change_run_id", sa.Uuid(), nullable=True),
        sa.Column("display_initial", sa.Unicode(length=1), nullable=False),
        sa.Column("preferred_language", sa.Unicode(length=16), nullable=False),
        sa.CheckConstraint(
            "valid_to_utc IS NULL OR valid_to_utc > valid_from_utc",
            name=op.f("ck_customer_history_interval"),
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customer.id"], name=op.f("fk_customer_history_customer_id_customer")
        ),
        sa.PrimaryKeyConstraint("customer_id", "valid_from_utc", name=op.f("pk_customer_history")),
    )
    op.create_index(
        "ux_customer_history_open",
        "customer_history",
        ["customer_id"],
        unique=True,
        sqlite_where=sa.text("valid_to_utc IS NULL"),
        mssql_where=sa.text("valid_to_utc IS NULL"),
    )
    op.create_table(
        "account_history",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column(
            "valid_from_utc",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=False,
        ),
        sa.Column(
            "valid_to_utc",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=True,
        ),
        sa.Column("change_run_id", sa.Uuid(), nullable=True),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("product_code", sa.Unicode(length=32), nullable=False),
        sa.Column("currency", sa.Unicode(length=3), nullable=False),
        sa.Column("status", sa.Unicode(length=32), nullable=False),
        sa.CheckConstraint(
            "valid_to_utc IS NULL OR valid_to_utc > valid_from_utc",
            name=op.f("ck_account_history_interval"),
        ),
        sa.ForeignKeyConstraint(
            ["account_id"], ["account.id"], name=op.f("fk_account_history_account_id_account")
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customer.id"], name=op.f("fk_account_history_customer_id_customer")
        ),
        sa.ForeignKeyConstraint(
            ["team_id"], ["team.id"], name=op.f("fk_account_history_team_id_team")
        ),
        sa.PrimaryKeyConstraint("account_id", "valid_from_utc", name=op.f("pk_account_history")),
    )
    op.create_index(
        "ux_account_history_open",
        "account_history",
        ["account_id"],
        unique=True,
        sqlite_where=sa.text("valid_to_utc IS NULL"),
        mssql_where=sa.text("valid_to_utc IS NULL"),
    )
    op.create_table(
        "team_member_history",
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "valid_from_utc",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=False,
        ),
        sa.Column(
            "valid_to_utc",
            sa.DateTime().with_variant(mssql.DATETIME2(precision=6), "mssql"),
            nullable=True,
        ),
        sa.Column("change_run_id", sa.Uuid(), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "valid_to_utc IS NULL OR valid_to_utc > valid_from_utc",
            name=op.f("ck_team_member_history_interval"),
        ),
        sa.ForeignKeyConstraint(
            ["team_id", "user_id"],
            ["team_member.team_id", "team_member.user_id"],
            name=op.f("fk_team_member_history_team_id_team_member"),
        ),
        sa.PrimaryKeyConstraint(
            "team_id", "user_id", "valid_from_utc", name=op.f("pk_team_member_history")
        ),
    )
    op.create_index(
        "ux_team_member_history_open",
        "team_member_history",
        ["team_id", "user_id"],
        unique=True,
        sqlite_where=sa.text("valid_to_utc IS NULL"),
        mssql_where=sa.text("valid_to_utc IS NULL"),
    )

    # Baseline only: the pre-migration start of validity is unknown.
    if op.get_context().dialect.name == "mssql":
        now = "CAST(SYSUTCDATETIME() AS datetime2(6))"
        initial = "SUBSTRING(display_name, 1, 1)"
    else:
        now = "strftime('%Y-%m-%d %H:%M:%f', 'now') || '000'"
        initial = "substr(display_name, 1, 1)"
    op.execute(
        "INSERT INTO customer_history (customer_id, valid_from_utc, "
        "display_initial, preferred_language) SELECT id, "
        + now
        + ", "
        + initial
        + ", preferred_language FROM customer"
    )
    op.execute(
        "INSERT INTO account_history (account_id, valid_from_utc, customer_id, team_id, "
        "product_code, currency, status) SELECT id, "
        + now
        + ", customer_id, team_id, product_code, currency, status FROM account"
    )
    op.execute(
        "INSERT INTO team_member_history (team_id, user_id, valid_from_utc, enabled) "
        "SELECT team_id, user_id, " + now + ", enabled FROM team_member"
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only revision; restore an approved isolated backup instead.")
