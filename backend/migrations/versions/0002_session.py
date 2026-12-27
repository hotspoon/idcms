"""Add opaque session storage and append-only audit abstraction."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mssql import DATETIME2, NVARCHAR

revision = "0002_session"
down_revision = "0001_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    utc = sa.DateTime(timezone=False).with_variant(DATETIME2(precision=6), "mssql")
    op.create_table(
        "auth_session",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("access_hash", sa.Unicode(64), nullable=False),
        sa.Column("refresh_hash", sa.Unicode(64), nullable=False),
        sa.Column("issued_at", utc, nullable=False),
        sa.Column("access_expires_at", utc, nullable=False),
        sa.Column("refresh_expires_at", utc, nullable=False),
        sa.Column("revoked_at", utc),
        sa.Column("row_version", sa.BigInteger(), server_default="1", nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_session")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_auth_session_user_id_app_user")
        ),
        sa.UniqueConstraint("access_hash", name=op.f("uq_auth_session_access_hash")),
        sa.UniqueConstraint("refresh_hash", name=op.f("uq_auth_session_refresh_hash")),
        sa.CheckConstraint("row_version >= 1", name=op.f("ck_auth_session_version")),
        sa.CheckConstraint(
            "access_expires_at <= refresh_expires_at", name=op.f("ck_auth_session_expiry")
        ),
    )
    op.create_index(op.f("ix_auth_session_user_id"), "auth_session", ["user_id"])
    json_checks = []
    if op.get_context().dialect.name == "mssql":
        json_checks = [
            sa.CheckConstraint(
                "masked_before IS NULL OR ISJSON(masked_before) = 1",
                name=op.f("ck_audit_event_before_json"),
            ),
            sa.CheckConstraint(
                "masked_after IS NULL OR ISJSON(masked_after) = 1",
                name=op.f("ck_audit_event_after_json"),
            ),
        ]
    json_type = sa.UnicodeText().with_variant(NVARCHAR(None), "mssql")
    op.create_table(
        "audit_event",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("occurred_at", utc, nullable=False),
        sa.Column("actor_type", sa.Unicode(32), nullable=False),
        sa.Column("actor_id", sa.Uuid()),
        sa.Column("action", sa.Unicode(64), nullable=False),
        sa.Column("entity_type", sa.Unicode(32), nullable=False),
        sa.Column("entity_id", sa.Uuid()),
        sa.Column("outcome", sa.Unicode(32), nullable=False),
        sa.Column("trace_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid()),
        sa.Column("masked_before", json_type),
        sa.Column("masked_after", json_type),
        sa.Column("reason", sa.Unicode(128)),
        sa.Column("schema_version", sa.Integer(), server_default="1", nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_event")),
        *json_checks,
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only revision; restore an approved isolated backup instead.")
